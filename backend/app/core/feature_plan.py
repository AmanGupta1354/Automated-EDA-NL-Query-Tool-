"""
feature_plan.py — Which encoder or scaler each feature column needs, and why.

One decision per column, used in three places so they never disagree:
the "Encoding & scaling" advice shown to the user, the scikit-learn
preprocessor the baselines are scored with, and the starter code.

Groups:
  standard     numeric, roughly symmetric        -> StandardScaler
  robust       numeric with many outliers        -> RobustScaler
  log          numeric, long right tail          -> log1p, then StandardScaler
  passthrough  numeric already 0/1               -> no scaling
  onehot       category, few values, no order    -> OneHotEncoder
  ordinal      category with a natural order     -> OrdinalEncoder (that order)
  target       category with many values         -> TargetEncoder
Every group imputes missing values first (median for numbers, most
frequent value for categories).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import (
    FunctionTransformer,
    OneHotEncoder,
    OrdinalEncoder,
    RobustScaler,
    StandardScaler,
    TargetEncoder,
)

SKEW_THRESHOLD = 1.0
OUTLIER_SHARE = 0.05
ONE_HOT_MAX_VALUES = 15
ONE_HOT_MAX_CATEGORIES = 20
MIN_ORDINAL_VALUES = 3
RANDOM_STATE = 42

# Common ordered scales. A column is ordinal when all of its values (case
# and spacing ignored) come from one of these, and at least 3 appear.
ORDERED_SCALES = [
    ["very low", "low", "medium", "high", "very high"],
    ["xxs", "xs", "s", "m", "l", "xl", "xxl", "xxxl"],
    ["extra small", "small", "medium", "large", "extra large"],
    ["very poor", "poor", "fair", "average", "good", "very good", "excellent"],
    ["never", "rarely", "sometimes", "often", "always"],
    ["strongly disagree", "disagree", "neutral", "agree", "strongly agree"],
    ["none", "beginner", "basic", "intermediate", "advanced", "expert"],
    ["first", "second", "third", "fourth", "fifth"],
    ["1st", "2nd", "3rd", "4th", "5th"],
    ["cold", "cool", "mild", "warm", "hot"],
    ["junior", "mid", "senior", "lead", "principal"],
]

TREE_MODEL_NOTE = (
    "Scaling matters for Logistic/Linear Regression, KNN, SVM and neural networks, which "
    "compare feature values directly. Tree models (Random Forest, Gradient Boosting) split "
    "on one feature at a time, so they don't need scaling, though it doesn't hurt."
)


@dataclass
class Transform:
    group: str
    label: str
    why: str
    categories: list[str] | None = None


def _outlier_share(s: pd.Series) -> float:
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    if iqr <= 0:
        return 0.0
    return float(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).mean())


def numeric_transform(series: pd.Series) -> Transform:
    """Pick a scaler for one numeric column (placeholder zeros already NaN)."""
    s = series.dropna().astype(float)
    if len(s) == 0:
        return Transform("standard", "StandardScaler", "No values to inspect; standard scaling is the default.")
    if set(s.unique()) <= {0.0, 1.0}:
        return Transform("passthrough", "No scaling (already 0/1)", "Values are already 0 or 1, the scale every model handles.")
    skew = float(s.skew()) if len(s) > 2 else 0.0
    if skew > SKEW_THRESHOLD and (s >= 0).all():
        return Transform(
            "log", "log1p, then StandardScaler",
            f"Long right tail (skew {skew:.1f}): a few very large values. log1p pulls them in so they don't dominate, then scaling centres the values.",
        )
    share = _outlier_share(s)
    if share > OUTLIER_SHARE:
        return Transform(
            "robust", "RobustScaler",
            f"{share:.0%} of values are outliers. RobustScaler uses the median and IQR, so a few extreme values don't squash everything else.",
        )
    return Transform(
        "standard", "StandardScaler",
        "Roughly symmetric with few outliers: scale to mean 0 and standard deviation 1.",
    )


def _ordinal_order(values: list[str]) -> list[str] | None:
    normalised = {v: " ".join(str(v).strip().lower().replace("_", " ").replace("-", " ").split()) for v in values}
    present = set(normalised.values())
    for scale in ORDERED_SCALES:
        if present <= set(scale):
            by_norm = {n: v for v, n in normalised.items()}
            return [by_norm[level] for level in scale if level in present]
    return None


def categorical_transform(series: pd.Series) -> Transform:
    """Pick an encoder for one categorical column."""
    values = [str(v) for v in series.dropna().unique()]
    n = len(values)
    if n >= MIN_ORDINAL_VALUES:
        order = _ordinal_order(values)
        if order:
            return Transform(
                "ordinal", "OrdinalEncoder (" + " < ".join(order) + ")",
                "The values have a natural order, so encode them as 0, 1, 2... in that order. One-hot would throw the order away.",
                order,
            )
    if n == 2:
        return Transform(
            "onehot", "OneHotEncoder (2 values: one 0/1 column is enough)",
            "Two categories: a single yes/no column carries all the information.",
        )
    if n <= ONE_HOT_MAX_VALUES:
        return Transform(
            "onehot", "OneHotEncoder",
            f"{n} categories with no order: one 0/1 column per category, so the model doesn't assume one category is 'bigger' than another.",
        )
    return Transform(
        "target", "TargetEncoder",
        f"{n} categories are too many for one-hot (it would add {n} columns). TargetEncoder replaces each category with the average "
        "target value for it, learned inside cross-validation to avoid leakage.",
    )


# ---- building the sklearn preprocessor ---------------------------------------


def _log1p(x):
    return np.log1p(np.clip(x, 0, None))


def _group_pipeline(group: str, categories: list[list[str]] | None = None) -> Pipeline:
    if group == "standard":
        return Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
    if group == "robust":
        return Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", RobustScaler())])
    if group == "log":
        return Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("log", FunctionTransformer(_log1p, feature_names_out="one-to-one")),
            ("scale", StandardScaler()),
        ])
    if group == "passthrough":
        return Pipeline([("impute", SimpleImputer(strategy="most_frequent"))])
    if group == "onehot":
        return Pipeline([
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("encode", OneHotEncoder(handle_unknown="infrequent_if_exist", max_categories=ONE_HOT_MAX_CATEGORIES, drop="if_binary")),
        ])
    if group == "ordinal":
        return Pipeline([
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("encode", OrdinalEncoder(categories=categories, handle_unknown="use_encoded_value", unknown_value=-1)),
        ])
    if group == "target":
        return Pipeline([
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("encode", TargetEncoder(random_state=RANDOM_STATE)),
        ])
    raise ValueError(f"Unknown group {group!r}")


GROUP_ORDER = ["standard", "robust", "log", "passthrough", "onehot", "ordinal", "target"]


def grouped(plans: list[tuple[str, Transform]]) -> dict[str, list[tuple[str, Transform]]]:
    groups: dict[str, list[tuple[str, Transform]]] = {}
    for column, t in plans:
        groups.setdefault(t.group, []).append((column, t))
    return {g: groups[g] for g in GROUP_ORDER if g in groups}


def build_preprocessor(plans: list[tuple[str, Transform]]) -> ColumnTransformer:
    transformers = []
    for group, members in grouped(plans).items():
        columns = [c for c, _ in members]
        categories = [t.categories for _, t in members] if group == "ordinal" else None
        transformers.append((group, _group_pipeline(group, categories), columns))
    return ColumnTransformer(transformers)


# ---- starter code -------------------------------------------------------------

_CODE = {
    "standard": "Pipeline([('impute', SimpleImputer(strategy='median')), ('scale', StandardScaler())])",
    "robust": "Pipeline([('impute', SimpleImputer(strategy='median')), ('scale', RobustScaler())])",
    "log": "Pipeline([('impute', SimpleImputer(strategy='median')), ('log', FunctionTransformer(np.log1p)), ('scale', StandardScaler())])",
    "passthrough": "SimpleImputer(strategy='most_frequent')",
    "onehot": "Pipeline([('impute', SimpleImputer(strategy='most_frequent')), ('encode', OneHotEncoder(handle_unknown='ignore', drop='if_binary'))])",
    "ordinal": "Pipeline([('impute', SimpleImputer(strategy='most_frequent')), ('encode', OrdinalEncoder(categories={categories!r}))])",
    "target": "Pipeline([('impute', SimpleImputer(strategy='most_frequent')), ('encode', TargetEncoder(random_state=42))])",
}
_COMMENTS = {
    "standard": "symmetric numbers -> StandardScaler",
    "robust": "numbers with outliers -> RobustScaler",
    "log": "long right tail -> log, then scale",
    "passthrough": "already 0/1",
    "onehot": "categories without order -> one-hot",
    "ordinal": "ordered categories -> 0, 1, 2 ...",
    "target": "many categories -> target encoding",
}
_IMPORTS = {
    "standard": {"StandardScaler"},
    "robust": {"RobustScaler"},
    "log": {"FunctionTransformer", "StandardScaler"},
    "passthrough": set(),
    "onehot": {"OneHotEncoder"},
    "ordinal": {"OrdinalEncoder"},
    "target": {"TargetEncoder"},
}


def preprocessor_code(plans: list[tuple[str, Transform]]) -> tuple[str, list[str], list[str]]:
    """Returns (preprocessing import line, variable lines, ColumnTransformer lines)."""
    groups = grouped(plans)
    names = sorted(set().union(*(_IMPORTS[g] for g in groups)) if groups else set())
    import_line = f"from sklearn.preprocessing import {', '.join(names)}" if names else ""

    variables, entries = [], []
    for group, members in groups.items():
        columns = [c for c, _ in members]
        variables.append(f"{group}_cols = {columns!r}  # {_COMMENTS[group]}")
        code = _CODE[group]
        if group == "ordinal":
            code = code.format(categories=[t.categories for _, t in members])
        entries.append(f"    ('{group}', {code}, {group}_cols),")
    transformer = ["prep = ColumnTransformer([", *entries, "])"]
    return import_line, variables, transformer
