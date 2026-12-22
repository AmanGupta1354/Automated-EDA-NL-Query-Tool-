"""
fast_answers.py — Answer common data questions without the language model.

On a CPU the local model writes about 5 tokens a second, so even a short
pandas plan costs 20-30 s. Most beginner questions are one of a handful of
shapes ("mean of Glucose", "average BMI by Outcome", "how many rows",
"correlation between Age and BMI"). Those are matched here by rules, turned
into the same kind of pandas code the model would write, and run through
the same safety checker and result formatter, in milliseconds.

The rules are deliberately narrow: any filter word, comparison or column the
rules cannot place makes them step aside (return None) and the question goes
to the model. A wrong instant answer is worse than a slow right one.
"""

from __future__ import annotations

import re
import time

import pandas as pd

from app.core.chat_router import mentioned_columns
from app.core.code_safety import run_code, validate_code
from app.core.nl_query_agent import ALL_COLUMNS_PHRASE, QueryAnswer, format_result

# word -> pandas aggregation
AGGREGATES = [
    (r"\b(mean|average|avg)\b", "mean"),
    (r"\bmedian\b", "median"),
    (r"\b(sum|total)\b", "sum"),
    (r"\b(min|minimum|lowest|smallest)\b", "min"),
    (r"\b(max|maximum|highest|largest|biggest)\b", "max"),
    (r"\b(std|standard deviation|stdev)\b", "std"),
    (r"\bvariance\b", "var"),
    (r"\b(unique|distinct)\b", "nunique"),
]
AGG_LABEL = {
    "mean": "Mean", "median": "Median", "sum": "Sum", "min": "Minimum", "max": "Maximum",
    "std": "Standard deviation", "var": "Variance", "nunique": "Number of distinct values",
}
NUMERIC_AGGS = {"mean", "median", "sum", "std", "var"}

# Anything that narrows the rows means the question is not a plain
# aggregate; leave it to the model.
FILTER_WORDS = re.compile(
    r"\b(where|which|whose|when|if|only|except|excluding|without|between|greater|less|more than|fewer|"
    r"above|below|over|under|at least|at most|equal|equals|not|older|younger|higher than|lower than|"
    r"top|bottom|first|last|percent\w*|ratio|rate|proportion|share|per cent|compared?|difference|vs|versus)\b"
    r"|[<>=!]",
    re.IGNORECASE,
)
GROUP_SPLIT = re.compile(r"\s(?:by|per|for each|for every|grouped by|across|in each)\s", re.IGNORECASE)
ALL_COLUMNS = ALL_COLUMNS_PHRASE
COUNT_WORDS = re.compile(r"\b(how many|count|number of)\b", re.IGNORECASE)


def _q(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _code_str(column: str) -> str:
    return repr(str(column))


def _aggs_in(question: str) -> list[str]:
    found = []
    for pattern, agg in AGGREGATES:
        if re.search(pattern, question, re.IGNORECASE) and agg not in found:
            found.append(agg)
    return found


def _is_numeric(df: pd.DataFrame, column: str) -> bool:
    series = df[column]
    return pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)


# ---- the rules: each returns (code, explanation) or None -------------------------


def _table_shape(q: str, cols: list[str]):
    if cols:
        return None
    if re.search(r"\bhow many (rows|records|entries|samples|observations|data points)\b|\bnumber of (rows|records|samples)\b", q) \
            and not FILTER_WORDS.search(q) and not re.search(r"missing|null|duplicate", q):
        return "result = len(df)", "Number of rows in the dataset."
    if re.search(r"\bhow many (columns|features|variables|fields)\b|\bnumber of (columns|features)\b", q):
        return "result = df.shape[1]", "Number of columns in the dataset."
    if re.search(r"\b(shape|dimensions?|size) of (the |this |my )?(data|dataset|table)\b|\bwhat is the shape\b", q):
        return "result = pd.Series({'rows': df.shape[0], 'columns': df.shape[1]}, name='count')", "Rows and columns."
    if re.search(r"\b(list|show|what are|which are|name)( all)?( the)? (columns|column names|features)\b|\bcolumn names\b|\bdata ?types\b|\bdtypes\b", q):
        return "result = df.dtypes.astype(str).rename('type')", "Every column and its data type."
    return None


def _missing(q: str, cols: list[str]):
    if not re.search(r"\b(missing|null|nulls|nan|nans|empty|blank)\b", q):
        return None
    if re.search(r"\bwhich (columns?|features?|variables?)\b", q) and not cols:
        return "m = df.isna().sum()\nresult = m[m > 0].sort_values(ascending=False).rename('missing')", "Columns that have missing values."
    if FILTER_WORDS.search(re.sub(r"\bat least one\b", "", q)):
        return None
    if re.search(r"\brows?\b.*\b(at least one|any|some)\b|\b(rows?|records?)\b.*\b(have|has|having|with|contain\w*)\b.*\bmissing", q) and not cols:
        return "result = int(df.isna().any(axis=1).sum())", "Rows with at least one missing value."
    if len(cols) == 1:
        c = _code_str(cols[0])
        return f"result = int(df[{c}].isna().sum())", f"Missing values in {cols[0]}."
    if cols:
        return f"result = df[{cols!r}].isna().sum().rename('missing')", "Missing values per column."
    if re.search(r"\btotal\b|\bin total\b|\boverall\b", q):
        return "result = int(df.isna().sum().sum())", "Total missing values in the dataset."
    return "result = df.isna().sum().rename('missing')", "Missing values per column."


def _duplicates(q: str, cols: list[str]):
    if re.search(r"\bduplicate", q) and not cols:
        return "result = int(df.duplicated().sum())", "Fully duplicated rows."
    return None


def _correlation(q: str, cols: list[str], df: pd.DataFrame):
    if not re.search(r"\bcorrelat\w*|\bcorr\b", q):
        return None
    if any(not _is_numeric(df, c) for c in cols):
        return None
    if len(cols) == 2:
        a, b = map(_code_str, cols)
        return f"result = float(df[{a}].corr(df[{b}]))", f"Pearson correlation between {cols[0]} and {cols[1]}."
    if len(cols) == 1:
        c = _code_str(cols[0])
        code = (
            f"corr = df.corr(numeric_only=True)[{c}].drop({c})\n"
            "result = corr.reindex(corr.abs().sort_values(ascending=False).index).round(3).rename('correlation')"
        )
        return code, f"Correlation of every numeric column with {cols[0]}, strongest first."
    if not cols:
        return "result = df.corr(numeric_only=True).round(3)", "Pearson correlation matrix of the numeric columns."
    return None


def _value_counts(q: str, cols: list[str]):
    if len(cols) != 1:
        return None
    c = _code_str(cols[0])
    if re.search(r"\b(value counts?|distribution|breakdown|frequenc\w*|how many of each|count of each|counts? (of|for) each|counts? per)\b", q):
        return f"result = df[{c}].value_counts()", f"How often each value of {cols[0]} occurs."
    if re.search(r"\b(most|least) (common|frequent|popular)\b|\bmode\b", q):
        ascending = "least" in q
        code = f"result = df[{c}].value_counts(ascending={ascending}).head(5)"
        return code, f"The {'least' if ascending else 'most'} common values of {cols[0]}."
    if re.search(r"\b(unique|distinct) values\b|\bwhat values\b|\blist (the )?values\b", q) and not COUNT_WORDS.search(q):
        return f"result = pd.Series(df[{c}].dropna().unique(), name={c})", f"The distinct values of {cols[0]}."
    return None


def _describe(q: str, cols: list[str]):
    if not re.search(r"\b(describe|summary|summari[sz]e|statistics|stats)\b", q):
        return None
    if cols:
        return f"result = df[{cols!r}].describe().T", "Summary statistics."
    return "result = df.describe().T", "Summary statistics of the numeric columns."


GROUP_TAIL_FILLER = {"the", "a", "an", "each", "every", "value", "values", "its", "their", "column"}


def _group_column(q: str, cols: list[str]) -> tuple[str, str] | None:
    """For "<something> by <column>", the text before the split and the
    group column. The words after "by" must be the column and nothing else:
    "by age group" or "by Age bucket" asks for bins, not raw Age values."""
    parts = GROUP_SPLIT.split(f" {q} ", maxsplit=1)
    if len(parts) != 2 or not cols:
        return None
    before, after = parts
    found = mentioned_columns(after, cols)
    if len(found) != 1:
        return None
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", found[0]).lower()
    rest = re.sub(r"[^a-z0-9 ]+", " ", after.lower())
    for form in (spaced, spaced.replace(" ", ""), found[0].lower()):
        rest = re.sub(rf"\b{re.escape(form)}\b", " ", rest)
    if set(rest.split()) - GROUP_TAIL_FILLER:
        return None
    return before, found[0]


def _group_by(q: str, cols: list[str], df: pd.DataFrame):
    split = _group_column(q, cols)
    if split is None:
        return None
    before, group = split
    group_cols = [group]
    value_cols = [c for c in cols if c in mentioned_columns(before, cols) and c not in group_cols]
    if len(group_cols) != 1:
        return None
    g = _code_str(group_cols[0])
    aggs = _aggs_in(before)
    if not value_cols and COUNT_WORDS.search(before) and not aggs:
        return f"result = df.groupby({g}).size().rename('count')", f"Number of rows for each {group_cols[0]}."
    if len(aggs) != 1 or not value_cols:
        return None
    agg = aggs[0]
    if agg in NUMERIC_AGGS and any(not _is_numeric(df, c) for c in value_cols):
        return None
    selector = f"[{_code_str(value_cols[0])}]" if len(value_cols) == 1 else f"[{value_cols!r}]"
    code = f"result = df.groupby({g}){selector}.{agg}()"
    return code, f"{AGG_LABEL[agg]} of {', '.join(value_cols)} for each {group_cols[0]}."


def _aggregate(q: str, cols: list[str], df: pd.DataFrame):
    aggs = _aggs_in(q)
    if not aggs:
        return None
    if not cols:
        if not ALL_COLUMNS.search(q):
            return None
        if aggs == ["nunique"]:
            return "result = df.nunique().rename('distinct')", "Number of distinct values in each column."
        expr = f".{aggs[0]}()" if len(aggs) == 1 else f".agg({aggs!r}).T"
        label = AGG_LABEL[aggs[0]] if len(aggs) == 1 else "Statistics"
        return f"result = df.select_dtypes('number'){expr}", f"{label} of each numeric column."
    if any(a in NUMERIC_AGGS for a in aggs) and any(not _is_numeric(df, c) for c in cols):
        return None
    if len(cols) == 1:
        c = _code_str(cols[0])
        if len(aggs) == 1:
            return f"result = df[{c}].{aggs[0]}()", f"{AGG_LABEL[aggs[0]]} of {cols[0]}."
        return f"result = df[{c}].agg({aggs!r})", f"{', '.join(AGG_LABEL[a] for a in aggs)} of {cols[0]}."
    expr = f".{aggs[0]}()" if len(aggs) == 1 else f".agg({aggs!r}).T"
    return f"result = df[{cols!r}]{expr}", f"{AGG_LABEL[aggs[0]] if len(aggs) == 1 else 'Statistics'} of {', '.join(cols)}."


# ---- entry point --------------------------------------------------------------


def try_fast_answer(df: pd.DataFrame, question: str) -> QueryAnswer | None:
    """An instant answer for a common question shape, or None to let the
    model handle it."""
    started = time.perf_counter()
    q = _q(question)
    cols = mentioned_columns(question, [str(c) for c in df.columns])

    # Grouped only when "by/per/for each" is followed by a column name;
    # "missing values per column" is not a group-by.
    grouped = bool(GROUP_SPLIT.search(f" {q} ")) and bool(
        mentioned_columns(GROUP_SPLIT.split(f" {q} ", maxsplit=1)[-1], cols)
    )
    plan = None if grouped else (_table_shape(q, cols) or _missing(q, cols) or _duplicates(q, cols))
    if plan is None and grouped and not FILTER_WORDS.search(q):
        # "X by Y" is only ever answered as a group-by, never as a plain
        # aggregate that would silently ignore the grouping.
        plan = _group_by(q, cols, df)
    elif plan is None and not FILTER_WORDS.search(q):
        plan = _correlation(q, cols, df) or _value_counts(q, cols) or _describe(q, cols) or _aggregate(q, cols, df)
    elif plan is None and not grouped and re.search(r"\bcorrelat", q) and not re.search(r"\b(where|when|if|only)\b|[<>=]", q):
        # "correlation between A and B" uses a filter word ("between").
        plan = _correlation(q, cols, df)
    if plan is None:
        return None

    code, explanation = plan
    try:
        validate_code(code)
        result = run_code(code, df)
    except Exception:  # noqa: BLE001 — any surprise: let the model try instead
        return None

    result_type, answer, table = format_result(result)
    return QueryAnswer(
        answer=answer,
        result_type=result_type,
        generated_code=code,
        explanation=explanation,
        table=table,
        columns_used=cols,
        attempts=0,
        duration_ms=int((time.perf_counter() - started) * 1000),
        engine="rules",
    )
