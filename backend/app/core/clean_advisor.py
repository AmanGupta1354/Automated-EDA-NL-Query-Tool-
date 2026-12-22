"""
clean_advisor.py — Recommend a cleaning method for each column that needs one.

The Clean panel stays user-directed: nothing here changes the data. For
each column with missing values (or zeros that are probably placeholders
for "missing"), it returns one recommended method with the reason, plus
every other valid method with when it would be the better choice. The
user picks one, and apply_cleaning_method does the work after they
confirm.

Rules, in order:
  1. zeros used as "missing"      -> zeros_to_nan first (then impute)
  2. mostly missing (>= 60%)      -> drop_column
  3. a handful of rows on a big
     dataset (< 1% and >= 1000)   -> drop_rows
  4. numeric, strongly related to
     other numeric columns         -> knn
  5. numeric, skewed or outliers   -> median
  6. numeric, symmetric            -> mean
  7. categorical, > 20% missing    -> constant "Unknown" (missingness may
                                      carry information)
  8. categorical                   -> mode
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from app.core.cleaning import _is_numeric_column
from app.core.ml_guide import _hidden_zero_columns

DROP_COLUMN_PCT = 60.0
DROP_ROWS_PCT = 1.0
DROP_ROWS_MIN_ROWS = 1000
KNN_MIN_R = 0.5
KNN_MAX_PCT = 30.0
SKEW_LIMIT = 1.0
OUTLIER_SHARE = 0.05
UNKNOWN_PCT = 20.0

WHEN = {
    "mean": "Use when the values are roughly symmetric with no big outliers; the mean is then a typical value.",
    "median": "Use when the values are skewed or have outliers; the median isn't pulled by extreme values.",
    "knn": "Use when this column is related to other numeric columns; it fills each gap from the 5 most similar rows. Slower, but more realistic.",
    "constant": "Use when 'missing' means something on its own (e.g. 0 or 'Unknown'), or a domain rule gives the value.",
    "mode": "Use for categories with a few missing values: fill with the most common category.",
    "drop_rows": "Use when only a few rows are missing and you have plenty of data. Throws those rows away.",
    "zeros_to_nan": "Use when 0 is impossible for this measurement (blood pressure, weight); it marks those zeros as missing so they can be imputed.",
    "drop_column": "Use when most values are missing, or the column isn't useful. Removes the whole column.",
}
NUMERIC_ORDER = ["zeros_to_nan", "median", "mean", "knn", "constant", "drop_rows", "drop_column"]
CATEGORICAL_ORDER = ["mode", "constant", "drop_rows", "drop_column"]


def _outlier_share(s: pd.Series) -> float:
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    if iqr <= 0:
        return 0.0
    return float(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).mean())


def _strongest_partner(df: pd.DataFrame, column: str) -> tuple[str | None, float]:
    numeric = [c for c in df.columns if c != column and _is_numeric_column(df, c)]
    if not numeric:
        return None, 0.0
    corr = df[numeric].corrwith(df[column]).abs().dropna()
    if corr.empty:
        return None, 0.0
    return str(corr.idxmax()), float(corr.max())


def _numeric_choice(df: pd.DataFrame, column: str, pct: float, n_rows: int) -> tuple[str, str, Any]:
    s = df[column].dropna().astype(float)
    partner, r = _strongest_partner(df, column)
    if partner and r >= KNN_MIN_R and pct <= KNN_MAX_PCT:
        return "knn", (
            f"'{column}' is related to '{partner}' (r = {r:.2f}), so similar rows give a good estimate for each gap, "
            "better than one value for everybody."
        ), None
    skew = float(s.skew()) if len(s) > 2 else 0.0
    outliers = _outlier_share(s) if len(s) else 0.0
    if abs(skew) > SKEW_LIMIT or outliers > OUTLIER_SHARE:
        detail = f"skewed (skew {skew:.1f})" if abs(skew) > SKEW_LIMIT else f"{outliers:.0%} outliers"
        return "median", (
            f"The values are {detail}. The median ({s.median():g}) is a typical value; "
            f"the mean ({s.mean():.4g}) is pulled toward the extremes."
        ), None
    return "mean", (
        f"The values are roughly symmetric, so the mean ({s.mean():.4g}) and median ({s.median():g}) agree; "
        "the mean is a fine fill."
    ), None


def suggest_cleaning(df: pd.DataFrame) -> list[dict[str, Any]]:
    n_rows = len(df)
    numeric_cols = [c for c in df.columns if _is_numeric_column(df, c)]
    zeros = {c: (share, smallest) for c, share, smallest in _hidden_zero_columns(df, numeric_cols)}
    suggestions = []

    for col in df.columns:
        missing = int(df[col].isna().sum())
        if not missing and col not in zeros:
            continue
        pct = 100.0 * missing / n_rows if n_rows else 0.0
        is_num = col in numeric_cols
        value = None

        if col in zeros:
            share, smallest = zeros[col]
            method = "zeros_to_nan"
            why = (
                f"{share:.1%} of rows are 0, but the smallest real value is {smallest:g}, so 0 almost certainly means "
                "'not measured'. Mark these as missing first; you'll then get a suggestion for filling them."
            )
        elif pct >= DROP_COLUMN_PCT:
            method, why = "drop_column", f"{pct:.0f}% of values are missing: there's too little left to fill from."
        elif pct < DROP_ROWS_PCT and n_rows >= DROP_ROWS_MIN_ROWS:
            method, why = "drop_rows", f"Only {missing} of {n_rows} rows ({pct:.2f}%) are missing; dropping them loses almost nothing."
        elif is_num:
            method, why, value = _numeric_choice(df, col, pct, n_rows)
        elif pct > UNKNOWN_PCT:
            method, value = "constant", "Unknown"
            why = (
                f"{pct:.0f}% missing is a lot to fill with one category. 'Unknown' keeps those rows and lets the model "
                "learn if being missing matters."
            )
        else:
            mode = df[col].mode(dropna=True)
            top = str(mode.iloc[0]) if len(mode) else "?"
            method, why = "mode", f"Few values are missing; fill them with the most common category ('{top}')."

        order = NUMERIC_ORDER if is_num else CATEGORICAL_ORDER
        alternatives = [
            {"method": m, "when": WHEN[m]}
            for m in order
            if m != method and (m != "zeros_to_nan" or col in zeros)
        ]
        suggestions.append({
            "column": str(col),
            "kind": "numeric" if is_num else "categorical",
            "missing_count": missing,
            "missing_pct": round(pct, 2),
            "zero_count": int((df[col] == 0).sum()) if col in zeros else 0,
            "recommended": {"method": method, "value": value, "why": why},
            "alternatives": alternatives,
        })

    # Placeholder zeros first (they hide missing values), then most missing.
    suggestions.sort(key=lambda s: (s["recommended"]["method"] != "zeros_to_nan", -s["missing_pct"]))
    return suggestions

