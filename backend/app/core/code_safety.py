"""
code_safety.py — Static checks and a restricted runner for LLM-written
pandas code.

The NL-Query engine executes code that a language model wrote. This
module narrows what that code can do:

- validate_code() parses the code and rejects imports, dunder access,
  dangerous builtins (eval, exec, open, ...) and pandas file I/O
  (to_csv, read_csv, ...), before anything runs. From pandas and numpy
  themselves, only the functions on a list are allowed.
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
import re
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
    "to_dict", "to_list", "to_numpy", "to_frame",
    "to_datetime", "to_numeric", "to_timedelta", "to_period", "to_timestamp",
}
BLOCKED_ATTRIBUTES = {
    "save", "savetxt", "load", "loadtxt", "fromfile", "tofile", "dump", "pipe",
    "plot", "hist", "boxplot", "style",  # can load other modules and templates
    "format_map", "ctypes", "gi_frame",  # lead to things that are not data
}

# The only parts of pandas and numpy that generated code may use. A list of
# forbidden ones is not enough: both contain modules that lead to os
# (pd.io.common.os), run code from a string (np.testing.runstring) or write
# files (pd.ExcelWriter, np.savez).
ALLOWED_FROM_LIBRARY = {
    "pd": set("""
        DataFrame Series Index MultiIndex RangeIndex DatetimeIndex PeriodIndex IntervalIndex
        Categorical CategoricalDtype Timestamp Timedelta Period Interval DateOffset Grouper NA NaT
        array concat merge merge_asof melt pivot pivot_table crosstab get_dummies wide_to_long
        cut qcut factorize unique isna isnull notna notnull
        date_range period_range timedelta_range interval_range
        to_datetime to_numeric to_timedelta
    """.split()),
    "np": set("""
        nan inf pi e newaxis ndarray generic number integer floating bool bool_ int32 int64
        float32 float64 object_ str_ datetime64 timedelta64
        array asarray arange linspace zeros ones full empty zeros_like ones_like full_like
        concatenate stack vstack hstack column_stack append reshape ravel transpose diag
        sum prod mean average median std var min max amin amax ptp percentile quantile
        nansum nanprod nanmean nanmedian nanstd nanvar nanmin nanmax nanpercentile nanquantile
        cumsum cumprod diff gradient corrcoef cov histogram histogram_bin_edges bincount digitize
        argmin argmax argsort nanargmin nanargmax sort unique count_nonzero nonzero argwhere flatnonzero
        where select clip round around nan_to_num any all isin isclose allclose array_equal
        searchsorted interp polyfit polyval dot outer trapezoid tril triu tril_indices triu_indices
        repeat tile flip roll split array_split take ndim shape size
    """.split())
    # sqrt, log, abs, isnan, maximum, logical_and, ...
    | {name for name in dir(np) if isinstance(getattr(np, name), np.ufunc)},
}

# These accept the name of another method as text.
METHODS_TAKING_A_FUNCTION = {"agg", "aggregate", "apply", "transform", "filter", "pivot_table", "crosstab"}
# A field such as {0.name} or {0[key]}
FORMAT_FIELD_WITH_LOOKUP = re.compile(r"\{[^{}:!]*[.\[]")
ALLOWED_STATEMENTS = (
    ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Expr, ast.If, ast.For,
    ast.Break, ast.Continue, ast.Pass,
)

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


def _attribute_problem(name: str) -> str | None:
    """Why generated code may not use this attribute, or None if it may."""
    if name.startswith("_"):
        return "Private and dunder attributes are not allowed."
    if name in ("query", "eval"):
        return f"'.{name}' is not allowed. Filter with df[...] instead."
    if name in BLOCKED_ATTRIBUTES:
        return f"'.{name}' is not allowed."
    if name.startswith(BLOCKED_ATTRIBUTE_PREFIXES) and name not in ALLOWED_TO_ATTRIBUTES:
        return f"'.{name}' (file or network I/O) is not allowed."
    return None


def _check_attribute(node: ast.Attribute) -> None:
    problem = _attribute_problem(node.attr)
    if problem:
        raise UnsafeCodeError(problem)
    library = node.value.id if isinstance(node.value, ast.Name) else None
    if library in ALLOWED_FROM_LIBRARY and node.attr not in ALLOWED_FROM_LIBRARY[library]:
        raise UnsafeCodeError(f"'{library}.{node.attr}' is not allowed. Use the methods of df instead.")
    if node.attr == "format":
        # '{0.x}'.format(df) reads the attribute x, which the checks here cannot see.
        text = node.value.value if isinstance(node.value, ast.Constant) else None
        if not isinstance(text, str) or FORMAT_FIELD_WITH_LOOKUP.search(text):
            raise UnsafeCodeError("'.format' is only allowed on a plain text such as '{:.2f}'. Use an f-string.")


def _check_function(node: ast.AST, assigned: set[str]) -> None:
    """Check what is given to df.agg() and the like. pandas looks up a name such
    as 'mean' on the DataFrame, so 'to_csv' would write a file. A name that is
    only put together while the code runs cannot be checked, so it is refused."""
    if isinstance(node, ast.Constant):
        problem = _attribute_problem(node.value) if isinstance(node.value, str) else None
        if problem:
            raise UnsafeCodeError(problem)
    elif isinstance(node, (ast.List, ast.Tuple)):
        for item in node.elts:
            _check_function(item, assigned)
    elif isinstance(node, ast.Dict):
        for item in node.values:
            _check_function(item, assigned)
    elif isinstance(node, ast.DictComp):
        _check_function(node.value, assigned)
    elif isinstance(node, ast.UnaryOp):
        _check_function(node.operand, assigned)
    else:
        # len, np.mean, pd.Series.nunique, str.upper or '{:.2f}'.format
        while isinstance(node, ast.Attribute):
            node = node.value
        known = SAFE_BUILTINS.keys() | ALLOWED_FROM_LIBRARY.keys()
        if not isinstance(node, ast.Constant) and not (
            isinstance(node, ast.Name) and node.id in known - assigned
        ):
            raise UnsafeCodeError("Write the function directly in the call, for example .agg('mean').")


def _check_function_arguments(call: ast.Call, assigned: set[str]) -> None:
    if any(isinstance(arg, ast.Starred) for arg in call.args):
        raise UnsafeCodeError(f"'*' is not allowed in .{call.func.attr}().")
    if call.func.attr in ("pivot_table", "crosstab"):
        # The columns come first, the function is the fourth argument or a later one.
        functions = call.args[3:] + [k.value for k in call.keywords if k.arg in ("aggfunc", None)]
    elif call.func.attr == "filter":
        # A function on groupby(...); on df it is a list of columns, next to like= and regex=.
        functions = call.args[:1] + [k.value for k in call.keywords if k.arg in ("func", None)]
    else:
        functions = call.args[:1]
        for keyword in call.keywords:
            value = keyword.value
            if keyword.arg != "func" and isinstance(value, ast.Tuple) and len(value.elts) == 2:
                value = value.elts[1]  # oldest=('age', 'max'): the first one is a column
            functions.append(value)
    for function in functions:
        _check_function(function, assigned)


def validate_code(code: str) -> ast.Module:
    """Parse code and reject anything outside plain pandas analysis.
    Returns the parsed tree so callers can inspect it further."""
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        raise CodeExecutionError(f"Generated code is not valid Python: {exc.msg}") from exc

    nodes = list(ast.walk(tree))  # a node always comes before the parts inside it
    assigned = {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    # `pd` is fine in `pd.concat` and `.agg` in `df.agg(...)`, but not on their own:
    # `p = pd` or `f = df.agg` would hide from the checks what is used later.
    used_directly: set[int] = set()

    for node in nodes:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            raise UnsafeCodeError("Imports are not allowed.")
        if isinstance(node, ast.Lambda) or (
            isinstance(node, ast.stmt) and not isinstance(node, ALLOWED_STATEMENTS)
        ):
            raise UnsafeCodeError(f"'{type(node).__name__}' statements are not allowed.")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            used_directly.add(id(node.func))
            if node.func.attr in METHODS_TAKING_A_FUNCTION:
                _check_function_arguments(node, assigned)
        if isinstance(node, ast.Attribute):
            used_directly.add(id(node.value))
            _check_attribute(node)
            if node.attr in METHODS_TAKING_A_FUNCTION and id(node) not in used_directly:
                raise UnsafeCodeError(f"'.{node.attr}' must be called directly.")
        if isinstance(node, ast.Name):
            if node.id in BLOCKED_NAMES:
                raise UnsafeCodeError(f"Use of '{node.id}' is not allowed.")
            if node.id.startswith("__"):
                raise UnsafeCodeError("Dunder names are not allowed.")
            if node.id in ALLOWED_FROM_LIBRARY and id(node) not in used_directly:
                raise UnsafeCodeError(f"'{node.id}' can only be used as '{node.id}.something'.")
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
