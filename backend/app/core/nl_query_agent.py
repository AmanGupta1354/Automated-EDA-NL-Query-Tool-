"""
nl_query_agent.py — NL-Query: plain-English question -> pandas -> answer.

NAMING NOTE: this feature is called "NL-Query" everywhere. It is NOT
semantic search: there are no embeddings and no vector similarity.

Pipeline:

    question + df schema
        -> planner LLM call returns JSON
           {answerable, columns_used, code, explanation, reason}
        -> guard: every column the plan names or the code reads must exist
        -> reviewer LLM call, only for columns whose name does not appear in
           the question: is each one what the question asks about, or a
           stand-in ("average income" answered with a fare column)?
        -> code_safety.run_code(): static check, restricted exec on a df copy
        -> on a bad column or a runtime error, the error goes back to the
           LLM and it tries again (self-correction)
        -> the Python result object is turned into number / table / text

Why not LangChain's create_pandas_dataframe_agent (used before):
- it is deprecated upstream (langchain-experimental);
- the model answered in prose, so the result type had to be guessed with
  a regex, and the actual numbers were whatever the model chose to write;
- small local models used it to answer questions about columns that do
  not exist by quietly picking another column.
Here the answer comes from the executed code's return value, never from
the model's prose; the planner must declare up front whether the
question is answerable, and a separate reviewer checks column choices.

Single entry point: answer_question(df, question, llm=None) -> QueryAnswer.
`llm` is anything with .invoke(messages) -> obj with .content (str); tests
pass a fake.
"""

from __future__ import annotations

import json
import math
import re
import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from app.core.code_safety import (
    CodeExecutionError,
    UnsafeCodeError,
    referenced_columns,
    run_code,
    validate_code,
)
from app.core.llm import CloudLLMError, LLMUnavailableError, build_chat_model

MAX_ATTEMPTS = 3
SAMPLE_VALUES_PER_COLUMN = 3
SAMPLE_VALUE_MAX_CHARS = 40
MAX_TABLE_ROWS = 100

SYSTEM_PROMPT = """You turn a question about a pandas DataFrame named `df` into pandas code.

DATAFRAME SCHEMA ({rows} rows):
{schema}

Reply with ONLY a JSON object with these keys:
  "answerable":   true or false
  "code":         Python code that stores the final answer in a variable named result
  "explanation":  what the code computes, under 10 words
  "reason":       when answerable is false, why; otherwise ""

RULES
1. Use only the columns listed in the schema, spelled exactly as shown.
2. If the question asks about something no column records, set "answerable" to false
   and "code" to "". Never substitute a different column: if the question asks for
   salary and there is no salary column, the question is not answerable, even if
   another numeric column exists.
3. Questions about the table itself (row count, column names, missing values,
   duplicates) are always answerable from df.
4. `df`, `pd` and `np` are already available. No imports, no file access, no plots,
   no print, no df.query or df.eval. Do not modify df.
5. "How many ..." questions: result is a count (an int), e.g. int(mask.sum()).
   Single-value answers: result is a number or string.
   Grouped or multi-value answers: result is a pandas Series or DataFrame.

EXAMPLES (for a different table with columns city, price, rooms)
Question: average price per city
{{"answerable": true, "code": "result = df.groupby('city')['price'].mean()", "explanation": "Mean price for each city.", "reason": ""}}
Question: what is the average rating?
{{"answerable": false, "code": "", "explanation": "", "reason": "There is no rating column. Available columns: city, price, rooms."}}
Question: how many listings have more than 3 rooms?
{{"answerable": true, "code": "result = int((df['rooms'] > 3).sum())", "explanation": "Count of rows where rooms is greater than 3.", "reason": ""}}
"""

# Second, narrow call: small models given the planner's many jobs still
# sometimes answer "average income" with a fare column. A focused yes/no
# review per column catches most of those stand-ins.
REVIEW_PROMPT = """You review which dataset columns an analysis used to answer a question.

Question: {question}

Columns the analysis used:
{columns}

For each column decide: does the question really ask about what this column records
(directly or through a synonym), or is the column a STAND-IN for something the dataset
does not contain? Using a column to filter, group or count is fine if the question
asks about it.

Examples:
- "average ticket price" using 'fare' (ticket fares): asked
- "survival rate by gender" using 'sex': asked
- "how many passengers are older than 30" using 'age': asked
- "average income" using 'fare' (ticket fares): stand_in, the dataset has no income
- "average height" using 'age': stand_in, age is not height
- "average rating" using 'price': stand_in, a price is not a rating

Reply with ONLY a JSON object:
{{"columns": [{{"column": "<name>", "verdict": "asked" or "stand_in", "missing": "<what the question wanted, when stand_in>"}}]}}
"""

# "mean of each numeric column" asks about every column, not a concept the
# data might lack, so there is nothing for the reviewer to catch.
ALL_COLUMNS_PHRASE = re.compile(
    r"\b(each|every|all|all the)\s+(numeric(al)?\s+|number\s+|categorical\s+)?(columns?|features?|variables?|fields?)\b"
    r"|\b(numeric(al)?|categorical)\s+(columns?|features?|variables?)\b",
    re.IGNORECASE,
)
MIN_NAME_TOKEN_LENGTH = 3


class NLQueryError(Exception):
    """The engine could not produce an answer (bad model output, code
    that keeps failing, unsafe code). Maps to 500 agent_execution_failed."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


@dataclass
class QueryAnswer:
    answer: str
    result_type: str  # "number" | "table" | "text" | "unanswerable"
    generated_code: str | None = None
    explanation: str | None = None
    table: dict[str, Any] | None = None
    columns_used: list[str] = field(default_factory=list)
    attempts: int = 0
    duration_ms: int = 0
    # "rules": answered by fast_answers without a model; otherwise the
    # engine ("cloud" / "local") that wrote the code.
    engine: str = "cloud"


class _RetryableError(Exception):
    """Feedback to send back to the model for another attempt."""


# ---- prompt ---------------------------------------------------------------


def _sample_values(series: pd.Series) -> str:
    values = series.dropna().unique()[:SAMPLE_VALUES_PER_COLUMN]
    return ", ".join(repr(v)[:SAMPLE_VALUE_MAX_CHARS] for v in values) or "all missing"


def describe_schema(df: pd.DataFrame) -> str:
    lines = []
    for col in df.columns:
        missing = int(df[col].isna().sum())
        missing_note = f", {missing} missing" if missing else ""
        lines.append(f"- {col!r} ({df[col].dtype}{missing_note}), e.g. {_sample_values(df[col])}")
    return "\n".join(lines)


def _build_messages(df: pd.DataFrame, question: str) -> list:
    system = SYSTEM_PROMPT.format(rows=len(df), schema=describe_schema(df))
    return [SystemMessage(content=system), HumanMessage(content=f"Question: {question}")]


# ---- model output -----------------------------------------------------------


def _parse_plan(raw: str) -> dict[str, Any]:
    text = raw.strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise _RetryableError("Your reply was not a JSON object. Reply with only the JSON object.")
    try:
        plan = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise _RetryableError(f"Your reply was not valid JSON ({exc.msg}).") from exc
    if not isinstance(plan, dict):
        raise _RetryableError("Your reply must be a JSON object.")
    return plan


def _as_column_list(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(v) for v in value]
    return []


def _check_columns(df: pd.DataFrame, plan: dict, code_columns: set[str]) -> list[str]:
    """Every column the plan declares or the code reads must exist.
    Returns the columns actually used, in df order."""
    available = {str(c) for c in df.columns}
    declared = set(_as_column_list(plan.get("columns_used")))
    unknown = sorted((declared | code_columns) - available)
    if unknown:
        raise _RetryableError(
            f"Column(s) {unknown} do not exist. Available columns: {sorted(available)}. "
            "If the question needs data that is not in these columns, set answerable to false."
        )
    used = code_columns or declared
    return [str(c) for c in df.columns if str(c) in used]


def _name_tokens(column: str) -> list[str]:
    tokens = re.split(r"[^a-z0-9]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", column).lower())
    return [t for t in tokens if len(t) >= MIN_NAME_TOKEN_LENGTH]


def columns_needing_review(question: str, columns: list[str]) -> list[str]:
    """Columns whose name does not appear in the question. 'max fare'
    using 'fare' is obviously fine; 'average income' using 'fare' is
    exactly the case a reviewer must look at."""
    # Whole-word prefix match: "fares" names 'fare' and "destination" names
    # 'home_dest', but "average" must not count as naming 'age'.
    words = re.findall(r"[a-z0-9]+", question.lower())
    return [
        c for c in columns
        if not any(w.startswith(t) for t in _name_tokens(c) for w in words)
    ]


def review_columns(llm, df: pd.DataFrame, question: str, columns: list[str]) -> dict[str, str]:
    """Ask the model, in a separate focused call, whether each column is
    what the question asks about. Returns {column: missing concept} for
    stand-ins. Fails open: an unreadable review never blocks an answer."""
    if not columns:
        return {}
    described = "\n".join(
        f"- {c!r} ({df[c].dtype}), e.g. {_sample_values(df[c])}" for c in columns
    )
    prompt = REVIEW_PROMPT.format(question=question, columns=described)
    try:
        reply = llm.invoke([HumanMessage(content=prompt)])
        parsed = _parse_plan(reply.content if hasattr(reply, "content") else str(reply))
    except Exception:  # noqa: BLE001 — a failed review must not block the answer
        return {}

    stand_ins: dict[str, str] = {}
    for item in parsed.get("columns") or []:
        if not isinstance(item, dict):
            continue
        column = str(item.get("column", ""))
        if column in columns and str(item.get("verdict", "")).lower() == "stand_in":
            stand_ins[column] = str(item.get("missing") or "").strip()
    return stand_ins


def _stand_in_message(df: pd.DataFrame, stand_ins: dict[str, str]) -> str:
    parts = []
    for column, missing in stand_ins.items():
        wanted = f"{missing!r}" if missing else "what the question asks for"
        parts.append(f"there is no column for {wanted} ('{column}' records something else)")
    available = ", ".join(str(c) for c in df.columns)
    return f"{'; '.join(parts).capitalize()}. Available columns: {available}."


# ---- result formatting ------------------------------------------------------


def _format_number(value: float) -> str:
    if float(value).is_integer():
        return f"{int(value):,}"
    if abs(value) >= 1:
        return f"{value:,.2f}"
    return f"{value:.4g}"


def _table_payload(frame: pd.DataFrame) -> dict[str, Any]:
    truncated = len(frame) > MAX_TABLE_ROWS
    shown = frame.head(MAX_TABLE_ROWS)
    split = json.loads(shown.to_json(orient="split", index=False, date_format="iso", default_handler=str))
    return {
        "columns": [str(c) for c in split["columns"]],
        "rows": split["data"],
        "total_rows": int(len(frame)),
        "truncated": truncated,
    }


def _to_frame(result: pd.Series | pd.DataFrame) -> pd.DataFrame:
    if isinstance(result, pd.Series):
        name = result.name if result.name is not None else "value"
        frame = result.to_frame(name=str(name))
    else:
        frame = result.copy()
    # A named index (groupby keys, value_counts labels) or a text index
    # (df.mean() gives one value per column name) is part of the answer;
    # a bare row-position index (from nlargest, filters) is not.
    labelled = isinstance(frame.index, pd.MultiIndex) or frame.index.name is not None
    if not labelled and not pd.api.types.is_integer_dtype(frame.index):
        frame.index = frame.index.rename("label")
        labelled = True
    if labelled:
        frame = frame.reset_index()
    else:
        frame = frame.reset_index(drop=True)
    frame.columns = [
        " / ".join(str(p) for p in c if str(p)) if isinstance(c, tuple) else str(c)
        for c in frame.columns
    ]
    return frame


def _is_boolean_mask(result: Any) -> bool:
    """A per-row True/False Series (e.g. `df['sex'] == 'female'`) is a
    half-finished computation, never the answer itself."""
    return (
        isinstance(result, pd.Series)
        and len(result) > 1
        and pd.api.types.is_bool_dtype(result)
        and isinstance(result.index, pd.RangeIndex)
    )


def format_result(result: Any) -> tuple[str, str, dict | None]:
    """Turn the executed code's `result` into (result_type, answer, table)."""
    if isinstance(result, np.generic):
        result = result.item()

    if isinstance(result, (pd.Series, pd.DataFrame)):
        frame = _to_frame(result)
        table = _table_payload(frame)
        noun = "row" if len(frame) == 1 else "rows"
        return "table", f"{len(frame):,} {noun}", table

    if isinstance(result, bool):
        return "text", "Yes" if result else "No", None

    if isinstance(result, (int, float)):
        if isinstance(result, float) and (math.isnan(result) or math.isinf(result)):
            return "text", "No value (the result is empty or undefined).", None
        return "number", _format_number(result), None

    if isinstance(result, (list, tuple, set, np.ndarray, pd.Index)):
        values = list(result)
        return "table", f"{len(values):,} values", _table_payload(pd.DataFrame({"value": values}))

    if isinstance(result, dict):
        frame = pd.DataFrame({"key": list(result.keys()), "value": list(result.values())})
        return "table", f"{len(frame):,} rows", _table_payload(frame)

    return "text", str(result), None


# ---- entry point -------------------------------------------------------------


def answer_question(df: pd.DataFrame, question: str, llm=None, engine: str = "cloud") -> QueryAnswer:
    """Answer a question about df (always the session's current
    working_df). Raises NLQueryError, CloudLLMError or LLMUnavailableError."""
    if not question or not question.strip():
        raise NLQueryError("Question cannot be empty.")

    started = time.perf_counter()
    llm = llm or build_chat_model(engine)
    messages = _build_messages(df, question.strip())
    last_error = "unknown error"
    last_code: str | None = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            reply = llm.invoke(messages)
        except CloudLLMError:
            raise
        except (ConnectionError, OSError) as exc:
            raise LLMUnavailableError(
                "Could not reach the local model. Make sure the Ollama app is running."
            ) from exc
        except Exception as exc:
            if "not found" in str(exc).lower():
                raise LLMUnavailableError(str(exc)) from exc
            raise NLQueryError(f"The language model call failed: {exc}") from exc

        raw = reply.content if hasattr(reply, "content") else str(reply)
        messages.append(AIMessage(content=raw))

        try:
            plan = _parse_plan(raw)

            if plan.get("answerable") is False:
                reason = str(plan.get("reason") or "").strip() or (
                    "This question cannot be answered from the columns in this dataset."
                )
                return QueryAnswer(
                    answer=reason,
                    result_type="unanswerable",
                    attempts=attempt,
                    duration_ms=_elapsed_ms(started),
                )

            code = str(plan.get("code") or "").strip()
            if not code:
                raise _RetryableError('"code" is empty but "answerable" is true.')
            last_code = code

            try:
                tree = validate_code(code)
            except UnsafeCodeError as exc:
                raise _RetryableError(f"That code is not allowed: {exc}") from exc
            except CodeExecutionError as exc:
                raise _RetryableError(str(exc)) from exc

            columns_used = _check_columns(df, plan, referenced_columns(tree))

            to_review = [] if ALL_COLUMNS_PHRASE.search(question) else columns_needing_review(question, columns_used)
            stand_ins = review_columns(llm, df, question, to_review)
            if stand_ins:
                return QueryAnswer(
                    answer=_stand_in_message(df, stand_ins),
                    result_type="unanswerable",
                    generated_code=code,
                    columns_used=columns_used,
                    attempts=attempt,
                    duration_ms=_elapsed_ms(started),
                )

            try:
                result = run_code(code, df)
            except (CodeExecutionError, UnsafeCodeError) as exc:
                raise _RetryableError(f"Running the code failed: {exc}") from exc

            if _is_boolean_mask(result):
                raise _RetryableError(
                    "`result` is a True/False value for every row, not an answer. "
                    "Aggregate it: count with .sum(), or filter rows with df[mask]."
                )

            result_type, answer, table = format_result(result)
            return QueryAnswer(
                answer=answer,
                result_type=result_type,
                generated_code=code,
                explanation=str(plan.get("explanation") or "").strip() or None,
                table=table,
                columns_used=columns_used,
                attempts=attempt,
                duration_ms=_elapsed_ms(started),
            )

        except _RetryableError as exc:
            last_error = str(exc)
            messages.append(
                HumanMessage(content=f"{last_error}\nReply again with only the corrected JSON object.")
            )

    hint = f" Last error: {last_error}"
    if last_code:
        hint += f" (code: {last_code})"
    raise NLQueryError(
        f"Could not answer after {MAX_ATTEMPTS} attempts. Try rephrasing the question.{hint}"
    )


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)
