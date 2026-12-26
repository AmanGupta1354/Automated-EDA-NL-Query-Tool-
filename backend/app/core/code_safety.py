"""
code_safety.py — Static checks and a restricted runner for LLM-written
pandas code.

The NL-Query engine executes code that a language model wrote. This
module narrows what that code can do:

- validate_code() parses the code and rejects imports, dunder access,
  dangerous builtins (eval, exec, open, ...) and pandas file I/O
  (to_csv, read_csv, ...), before anything runs.
- run_code() executes it with a whitelist of builtins, on a COPY of the
  DataFrame, in a daemon thread with a deadline enforced by a trace
  function (so an infinite loop is actually stopped, not just abandoned).

This is defence in depth, not a true sandbox: a determined attacker
with control of the model could still find a way out of a CPython
exec(). For a local, single-user tool it removes the realistic failure
modes (a model that writes files, imports os, or loops forever).
"""

from __future__ import annotations

import ast
import builtins
import sys
import threading
import time
from typing import Any

import numpy as np
import pandas as pd

EXECUTION_TIMEOUT_SECONDS = 10
# Extra wait after the deadline for the worker to notice it and stop.
JOIN_GRACE_SECONDS = 1

BLOCKED_NAMES = {
    "eval", "exec", "compile", "open", "input", "breakpoint", "exit", "quit",
    "__import__", "globals", "locals", "vars", "getattr", "setattr", "delattr",
    "help", "memoryview", "os", "sys", "subprocess", "shutil", "pathlib",
}

# pandas / numpy methods that touch the filesystem, network or clipboard.
BLOCKED_ATTRIBUTE_PREFIXES = ("to_", "read_")
ALLOWED_TO_ATTRIBUTES = {
    "to_dict", "to_list", "to_numpy", "to_frame", "to_string",
    "to_datetime", "to_numeric", "to_timedelta", "to_period", "to_timestamp",
}
BLOCKED_ATTRIBUTES = {"save", "savetxt", "load", "loadtxt", "fromfile", "tofile", "pipe"}

SAFE_BUILTIN_NAMES = (
    "abs", "all", "any", "bool", "dict", "enumerate", "filter", "float",
    "int", "isinstance", "len", "list", "map", "max", "min", "range",
    "reversed", "round", "set", "sorted", "str", "sum", "tuple", "zip",
    "True", "False", "None",
)
SAFE_BUILTINS = {name: getattr(builtins, name) for name in SAFE_BUILTIN_NAMES}


class UnsafeCodeError(Exception):
    """Generated code failed the static safety check."""


class CodeExecutionError(Exception):
    """Generated code raised, timed out, or produced no `result`."""


def validate_code(code: str) -> ast.Module:
    """Parse code and reject anything outside plain pandas analysis.
    Returns the parsed tree so callers can inspect it further."""
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise CodeExecutionError(f"Generated code is not valid Python: {exc.msg}") from exc

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            raise UnsafeCodeError("Imports are not allowed.")
        if isinstance(node, (ast.Global, ast.Nonlocal, ast.Lambda, ast.ClassDef,
                             ast.AsyncFunctionDef, ast.FunctionDef, ast.With,
                             ast.AsyncWith, ast.Try, ast.While, ast.Delete)):
            raise UnsafeCodeError(f"'{type(node).__name__}' statements are not allowed.")
        if isinstance(node, ast.Name) and node.id in BLOCKED_NAMES:
            raise UnsafeCodeError(f"Use of '{node.id}' is not allowed.")
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            raise UnsafeCodeError("Dunder names are not allowed.")
        if isinstance(node, ast.Attribute):
            attr = node.attr
            if attr.startswith("_"):
                raise UnsafeCodeError("Private and dunder attributes are not allowed.")
            if attr in BLOCKED_NAMES or attr in {"io", "common", "compat", "core", "lib", "ctypeslib"}:
                raise UnsafeCodeError(f"'.{attr}' is not allowed.")
            if attr in BLOCKED_ATTRIBUTES:
                raise UnsafeCodeError(f"'.{attr}' is not allowed.")
            if attr.startswith(BLOCKED_ATTRIBUTE_PREFIXES) and attr not in ALLOWED_TO_ATTRIBUTES:
                raise UnsafeCodeError(f"'.{attr}' (file or network I/O) is not allowed.")
    return tree


def _string_literals(node: ast.AST) -> set[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return {node.value}
    if isinstance(node, (ast.List, ast.Tuple)):
        return {
            elt.value
            for elt in node.elts
            if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
        }
    return set()


def _is_df_or_groupby(node: ast.AST) -> bool:
    if isinstance(node, ast.Name) and node.id == "df":
        return True
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "groupby"
    )


def referenced_columns(tree: ast.AST) -> set[str]:
    """Column names the code reads: string keys in df['x'], df[['a','b']],
    df.groupby('x') and df.groupby(...)['y']. Keys on other objects (for
    example a Series indexed by a category label) are not columns and
    are ignored."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and _is_df_or_groupby(node.value):
            names |= _string_literals(node.slice)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "groupby"
            and node.args
        ):
            names |= _string_literals(node.args[0])
    return names


CODE_FILENAME = "<nl-query>"


class _Deadline(BaseException):
    """Raised inside the worker thread to abort code past its deadline.
    A BaseException so generated code cannot swallow it with `except Exception`."""


def _execute(code: str, df: pd.DataFrame, deadline: float, outcome: dict) -> None:
    def tracer(frame, event, arg):
        # Checked on every Python-level function call, and on every line
        # of the generated code itself, so loops in the generated code
        # and long chains of pandas calls are both interrupted. A single
        # long-running C call (one huge numpy op) cannot be interrupted;
        # the thread is a daemon, so it never blocks shutdown.
        if time.monotonic() > deadline:
            raise _Deadline
        return tracer if frame.f_code.co_filename == CODE_FILENAME else None

    namespace: dict[str, Any] = {"__builtins__": SAFE_BUILTINS, "df": df, "pd": pd, "np": np}
    sys.settrace(tracer)
    try:
        exec(compile(code, CODE_FILENAME, "exec"), namespace)  # noqa: S102 — validated above
        if "result" not in namespace:
            outcome["error"] = CodeExecutionError(
                "Generated code did not assign a variable named `result`."
            )
        else:
            outcome["result"] = namespace["result"]
    except _Deadline:
        outcome["timeout"] = True
    except Exception as exc:
        outcome["error"] = CodeExecutionError(f"{type(exc).__name__}: {exc}")
    finally:
        sys.settrace(None)


def run_code(code: str, df: pd.DataFrame, timeout: float = EXECUTION_TIMEOUT_SECONDS) -> Any:
    """Validate, then run code against a copy of df and return `result`.

    The copy means generated code can never mutate the session's
    working_df.
    """
    validate_code(code)
    outcome: dict[str, Any] = {}
    worker = threading.Thread(
        target=_execute,
        args=(code, df.copy(), time.monotonic() + timeout, outcome),
        daemon=True,
        name="nl-query-exec",
    )
    worker.start()
    worker.join(timeout + JOIN_GRACE_SECONDS)

    if worker.is_alive() or outcome.get("timeout"):
        raise CodeExecutionError(f"Generated code ran longer than {timeout:g} s.")
    if "error" in outcome:
        raise outcome["error"]
    return outcome["result"]