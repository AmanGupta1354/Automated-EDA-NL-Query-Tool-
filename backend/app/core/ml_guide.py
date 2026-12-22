"""
ml_guide.py — "What should I do with this dataset?" for ML beginners.

Given a DataFrame and a target column, works out:
- the problem type (binary / multiclass classification, regression) and
  the class balance;
- what each column is for (feature, identifier to drop, leak, ...);
- data problems a beginner would miss (zeros that mean "missing", class
  imbalance, skew, outliers, collinear features, too few rows);
- an ordered preprocessing plan, the metric to judge models by, and
  which models to try and why;
- real cross-validated baseline scores for those models, so advice is
  backed by numbers from THIS dataset;
- a starter scikit-learn script that reproduces the best baseline.

Everything here is deterministic pandas / scikit-learn. The LLM never
produces facts for this report; it can only rephrase it for a beginner
(see explain_report), so it cannot invent numbers.
"""

from __future__ import annotations

import math
import re
import time
import warnings
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.model_selection import KFold, StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder

from app.core.eda import _classify_columns
from app.core.feature_plan import (
    TREE_MODEL_NOTE,
    Transform,
    build_preprocessor,
    categorical_transform,
    numeric_transform,
    preprocessor_code,
)

# ---- thresholds -------------------------------------------------------------

TARGET_NAME_HINTS = (
    "target", "label", "outcome", "class", "y", "survived", "churn", "price",
    "saleprice", "default", "fraud", "diagnosis", "result", "quality", "species",
    "status", "response", "is_fraud", "exited", "attrition",
)
MAX_CLASSES_FOR_NUMERIC_TARGET = 10
MAX_CLASSES = 50
ID_UNIQUE_RATIO = 0.95
HIGH_CARDINALITY_UNIQUE = 50
HIGH_CARDINALITY_RATIO = 0.5
HIGH_MISSING_PCT = 40.0
IMBALANCE_MEDIUM = 0.25
IMBALANCE_HIGH = 0.05
SKEW_THRESHOLD = 1.0
OUTLIER_SHARE = 0.05
COLLINEAR_R = 0.90
LEAKAGE_R = 0.95
SMALL_DATASET_ROWS = 1000
ROWS_PER_FEATURE = 10
SCALE_RATIO = 100.0
HIDDEN_ZERO_MIN_SHARE = 0.005
HIDDEN_ZERO_GAP_FACTOR = 5.0
MAX_BASELINE_ROWS = 5000
CV_FOLDS = 5
RANDOM_STATE = 42


class GuideError(Exception):
    """Invalid request for a guide (unknown target, unusable target).
    Maps to 400 invalid_target."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


@dataclass
class Finding:
    severity: str  # "high" | "medium" | "info"
    title: str
    detail: str
    action: str
    column: str | None = None


@dataclass
class ColumnPlan:
    column: str
    role: str  # "numeric" | "categorical" | "drop"
    reason: str
    encoding: str | None = None
    encoding_why: str | None = None


@dataclass
class ModelAdvice:
    name: str
    why: str
    watch_out: str


@dataclass
class GuideState:
    df: pd.DataFrame
    target: str
    findings: list[Finding] = field(default_factory=list)
    columns: list[ColumnPlan] = field(default_factory=list)
    transforms: dict[str, Transform] = field(default_factory=dict)


# ---- target and problem type ------------------------------------------------


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def _is_identifier(series: pd.Series, n_rows: int) -> bool:
    if n_rows < 20 or pd.api.types.is_float_dtype(series):
        return False
    return series.nunique(dropna=True) >= ID_UNIQUE_RATIO * n_rows


def guess_target(df: pd.DataFrame) -> str:
    """A column named like a target (outcome, label, price, ...), else
    the last column that is not an identifier."""
    by_norm = {_norm(c): str(c) for c in df.columns}
    for hint in TARGET_NAME_HINTS:
        if hint in by_norm:
            return by_norm[hint]
    for col in reversed(df.columns):
        if not _is_identifier(df[col], len(df)):
            return str(col)
    return str(df.columns[-1])


def detect_problem(target: pd.Series) -> dict[str, Any]:
    y = target.dropna()
    n_unique = int(y.nunique())
    if n_unique < 2:
        raise GuideError(f"Target '{target.name}' has fewer than 2 distinct values, so there is nothing to predict.")

    numeric = pd.api.types.is_numeric_dtype(y) and not pd.api.types.is_bool_dtype(y)
    integer_like = numeric and np.all(np.mod(y.astype(float), 1) == 0)
    is_classification = (not numeric) or (integer_like and n_unique <= MAX_CLASSES_FOR_NUMERIC_TARGET)

    if not is_classification:
        return {
            "type": "regression",
            "label": "Regression (predict a number)",
            "target_summary": {
                "min": float(y.min()), "max": float(y.max()),
                "mean": float(y.mean()), "skew": float(y.skew()) if len(y) > 2 else 0.0,
            },
        }

    if n_unique > MAX_CLASSES:
        raise GuideError(
            f"Target '{target.name}' has {n_unique} distinct values, too many classes for a "
            "classification guide. Pick a different target column."
        )

    counts = y.value_counts()
    balance = [
        {"value": str(v), "count": int(c), "pct": round(100 * c / len(y), 1)}
        for v, c in counts.items()
    ]
    binary = n_unique == 2
    return {
        "type": "binary_classification" if binary else "multiclass_classification",
        "label": "Binary classification (predict one of 2 classes)" if binary
        else f"Multiclass classification (predict one of {n_unique} classes)",
        "n_classes": n_unique,
        "class_balance": balance,
        "minority_share": round(float(counts.min() / len(y)), 4),
    }


# ---- column roles -------------------------------------------------------------


def _plan_columns(state: GuideState, problem: dict) -> None:
    df, target = state.df, state.target
    n_rows = len(df)
    types = _classify_columns(df.drop(columns=[target]))
    datetime_cols = set(types["datetime"])
    numeric_cols = set(types["numeric"])

    target_codes = None
    if problem["type"] != "regression":
        target_codes = df[target].astype("category").cat.codes.where(df[target].notna())

    for col in df.columns:
        if col == target:
            continue
        s = df[col]
        name = str(col)

        if s.isna().all():
            state.columns.append(ColumnPlan(name, "drop", "Every value is missing."))
            continue
        if s.nunique(dropna=True) <= 1:
            state.columns.append(ColumnPlan(name, "drop", "Same value in every row, so it carries no information."))
            continue
        if col in datetime_cols:
            state.columns.append(ColumnPlan(
                name, "drop",
                "Date/time column. Not used as-is in the baseline; extract parts like year, month and day of week as new features.",
            ))
            continue
        if _is_identifier(s, n_rows):
            state.columns.append(ColumnPlan(name, "drop", "Looks like an ID (a different value in almost every row). IDs don't generalise to new data."))
            continue

        if col in numeric_cols:
            y_num = df[target] if problem["type"] == "regression" else target_codes
            corr = s.corr(y_num.astype(float)) if y_num is not None else np.nan
            # Correlation alone can't prove leakage (a genuinely strong
            # feature looks the same), so flag it for the user and keep it.
            if not np.isnan(corr) and abs(corr) >= LEAKAGE_R:
                state.findings.append(Finding(
                    "high", "Possible target leakage",
                    f"'{name}' predicts '{target}' almost perfectly (r = {corr:.2f}).",
                    "Check whether this column is only known after the outcome happens. If it is, remove it: "
                    "the model would look great in testing and fail in real use. If it's a genuine predictor, keep it.",
                    name,
                ))
                state.columns.append(ColumnPlan(name, "numeric", f"Numeric feature (r = {corr:.2f} with the target; check for leakage)."))
                continue
            state.columns.append(ColumnPlan(name, "numeric", "Numeric feature."))
            continue

        n_unique = s.nunique(dropna=True)
        if n_unique > HIGH_CARDINALITY_UNIQUE and n_unique > HIGH_CARDINALITY_RATIO * n_rows:
            state.columns.append(ColumnPlan(
                name, "drop",
                f"Free text or high-cardinality category ({n_unique} distinct values). Not used in the baseline; needs text features or target encoding.",
            ))
            continue
        state.columns.append(ColumnPlan(name, "categorical", f"Category with {n_unique} values."))


def _zero_columns(state: GuideState) -> list[str]:
    return [f.column for f in state.findings if f.title == "Zeros that probably mean 'missing'"]


def _plan_transforms(state: GuideState) -> None:
    """Choose the encoder / scaler for each feature. Runs after the checks,
    so placeholder zeros are treated as missing, not as real values."""
    df = state.df
    zero_cols = _zero_columns(state)
    if zero_cols:
        df = df.copy()
        df[zero_cols] = df[zero_cols].replace(0, np.nan)
    for plan in state.columns:
        if plan.role == "numeric":
            t = numeric_transform(df[plan.column])
        elif plan.role == "categorical":
            t = categorical_transform(df[plan.column])
        else:
            continue
        state.transforms[plan.column] = t
        plan.encoding, plan.encoding_why = t.label, t.why


def _transform_plans(state: GuideState) -> list[tuple[str, Transform]]:
    return [(c, state.transforms[c]) for c in _features(state, "numeric") + _features(state, "categorical")]


def _encoding_report(state: GuideState) -> dict[str, Any]:
    rows = [
        {"column": c, "kind": "numeric" if c in _features(state, "numeric") else "categorical",
         "transform": t.label, "group": t.group, "why": t.why}
        for c, t in _transform_plans(state)
    ]
    return {"columns": rows, "note": TREE_MODEL_NOTE}


def _features(state: GuideState, role: str) -> list[str]:
    return [c.column for c in state.columns if c.role == role]


# ---- data checks ----------------------------------------------------------------


def _hidden_zero_columns(df: pd.DataFrame, numeric: list[str]) -> list[tuple[str, float, float]]:
    """Columns where 0 is probably a placeholder for "missing": zeros are
    common, yet the smallest non-zero value is far from zero compared with
    the usual step between values (Glucose = 0 next to values from 44 up;
    unlike Pregnancies, where 0, 1, 2 ... are all real)."""
    flagged = []
    for col in numeric:
        s = df[col].dropna()
        if len(s) == 0 or (s < 0).any():
            continue
        zero_share = float((s == 0).mean())
        if zero_share < HIDDEN_ZERO_MIN_SHARE:
            continue
        nonzero = np.sort(s[s > 0].unique())
        if len(nonzero) < 3:
            continue
        typical_step = float(np.median(np.diff(nonzero)))
        if typical_step > 0 and nonzero[0] >= HIDDEN_ZERO_GAP_FACTOR * typical_step:
            flagged.append((col, zero_share, float(nonzero[0])))
    return flagged


def _run_checks(state: GuideState, problem: dict) -> None:
    df, target, f = state.df, state.target, state.findings
    numeric = _features(state, "numeric")
    categorical = _features(state, "categorical")
    n_features = len(numeric) + len(categorical)
    n_rows = len(df)

    target_missing = int(df[target].isna().sum())
    if target_missing:
        f.append(Finding("high", "Rows with no target", f"{target_missing} rows have no value for '{target}'.",
                         "Drop these rows before training; a model can't learn from rows without an answer.", target))

    hidden_zeros = _hidden_zero_columns(df, numeric)
    for col, share, smallest in hidden_zeros:
        f.append(Finding(
            "high", "Zeros that probably mean 'missing'",
            f"'{col}' is 0 in {share:.1%} of rows, but its smallest real value is {smallest:g}. A value of 0 is likely a placeholder.",
            "Replace these zeros with NaN, then impute them (median) like other missing values.", col,
        ))
    # Distribution checks below must not mistake placeholder zeros for
    # real skew or outliers, so they run on a copy with zeros as NaN.
    clean = df
    if hidden_zeros:
        clean = df.copy()
        zero_cols = [c for c, _, _ in hidden_zeros]
        clean[zero_cols] = clean[zero_cols].replace(0, np.nan)

    for col in df.columns:
        if col == target:
            continue
        pct = 100 * df[col].isna().mean()
        if pct >= HIGH_MISSING_PCT:
            f.append(Finding("medium", "Mostly missing column", f"'{col}' is missing in {pct:.0f}% of rows.",
                             "Consider dropping it, or keep it with an extra 'was missing' indicator column.", str(col)))
        elif pct > 0 and col in numeric + categorical:
            how = "median" if col in numeric else "most frequent value"
            f.append(Finding("info", "Missing values", f"'{col}' is missing in {pct:.1f}% of rows.",
                             f"Impute with the {how} (the Clean panel does this, or use SimpleImputer in a pipeline).", str(col)))

    if problem["type"] != "regression":
        share = problem["minority_share"]
        if share < IMBALANCE_MEDIUM:
            sev = "high" if share < IMBALANCE_HIGH else "medium"
            f.append(Finding(
                sev, "Imbalanced classes",
                f"The smallest class is only {share:.1%} of rows. A model that always predicts the majority class would look accurate but be useless.",
                "Don't judge by accuracy. Use F1 / ROC-AUC / PR-AUC, stratified splits, and class_weight='balanced'.",
                target,
            ))

    for col in numeric:
        s = clean[col].dropna()
        if len(s) > 2 and abs(s.skew()) > SKEW_THRESHOLD and (s >= 0).all():
            f.append(Finding("info", "Skewed values", f"'{col}' is strongly skewed (skew {s.skew():.1f}).",
                             "For linear models try np.log1p on it. Tree models don't need this.", col))
        q1, q3 = s.quantile([0.25, 0.75])
        iqr = q3 - q1
        if iqr > 0:
            outliers = ((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).mean()
            if outliers > OUTLIER_SHARE:
                f.append(Finding("info", "Outliers", f"{outliers:.0%} of '{col}' values are outliers (outside 1.5 x IQR).",
                                 "Check they're real values, not errors. Tree models are robust to them; for linear models consider clipping.", col))

    if len(numeric) >= 2:
        corr = clean[numeric].corr().abs()
        seen = set()
        for a in numeric:
            for b in numeric:
                if a < b and corr.loc[a, b] >= COLLINEAR_R and (a, b) not in seen:
                    seen.add((a, b))
                    f.append(Finding("info", "Strongly correlated features",
                                     f"'{a}' and '{b}' move together (r = {corr.loc[a, b]:.2f}).",
                                     "They carry overlapping information. Fine for tree models; for linear models keep one or use Ridge."))

    if len(numeric) >= 2:
        spreads = clean[numeric].std().replace(0, np.nan).dropna()
        if len(spreads) >= 2 and spreads.max() / spreads.min() > SCALE_RATIO:
            f.append(Finding("info", "Features on very different scales",
                             f"'{spreads.idxmax()}' varies about {spreads.max() / spreads.min():.0f}x more than '{spreads.idxmin()}'.",
                             "Use StandardScaler for Logistic/Linear Regression, KNN and SVM. Tree models don't need scaling."))

    duplicates = int(df.duplicated().sum())
    if duplicates:
        f.append(Finding("medium", "Duplicate rows", f"{duplicates} rows are exact duplicates.",
                         "Remove them before splitting, or the same row can land in both train and test and inflate scores."))

    if n_rows < SMALL_DATASET_ROWS:
        f.append(Finding("info", "Small dataset", f"Only {n_rows} rows.",
                         f"Use {CV_FOLDS}-fold cross-validation instead of a single train/test split, and prefer simpler models."))
    if n_features and n_rows < ROWS_PER_FEATURE * n_features:
        f.append(Finding("medium", "Few rows per feature",
                         f"{n_rows} rows for {n_features} features (fewer than {ROWS_PER_FEATURE} rows per feature).",
                         "High risk of overfitting. Use regularised models (Ridge/Logistic with C<1) and fewer features."))

    order = {"high": 0, "medium": 1, "info": 2}
    f.sort(key=lambda x: order[x.severity])


# ---- recommendations --------------------------------------------------------------


def _metric(problem: dict) -> dict[str, Any]:
    if problem["type"] == "regression":
        return {
            "primary": "MAE",
            "others": ["RMSE", "R²"],
            "why": "MAE is the average error in the target's own units, which is easy to explain. RMSE punishes big misses more; R² says how much variation is explained (1.0 = perfect, 0 = no better than predicting the mean).",
        }
    if problem["type"] == "binary_classification":
        imbalanced = problem["minority_share"] < IMBALANCE_MEDIUM
        return {
            "primary": "ROC-AUC",
            "others": ["F1", "PR-AUC" if imbalanced else "Accuracy"],
            "why": "ROC-AUC measures how well the model ranks positives above negatives (0.5 = random, 1.0 = perfect), regardless of the decision threshold."
            + (" The classes are imbalanced, so accuracy is misleading here." if imbalanced else ""),
        }
    return {
        "primary": "Macro F1",
        "others": ["Accuracy"],
        "why": "Macro F1 averages F1 over classes, so small classes count as much as big ones.",
    }


def _models(problem: dict, state: GuideState) -> list[ModelAdvice]:
    n_rows = len(state.df)
    severities = {x.title for x in state.findings}
    imbalanced = "Imbalanced classes" in severities
    balance_tip = " Set class_weight='balanced' because the classes are imbalanced." if imbalanced else ""

    if problem["type"] == "regression":
        models = [
            ModelAdvice("Linear Regression (Ridge)",
                        "Start here: fast, and the coefficients show how each feature moves the prediction.",
                        "Assumes straight-line relationships; needs scaled features."),
            ModelAdvice("Random Forest Regressor",
                        "Captures non-linear patterns and feature interactions with almost no tuning; robust to outliers and unscaled data.",
                        "Can't predict outside the range of target values seen in training."),
            ModelAdvice("Gradient Boosting (HistGradientBoosting, XGBoost, LightGBM)",
                        "Usually the most accurate on tabular data, and handles missing values natively.",
                        "More settings to tune (learning rate, depth); overfits small data if left unchecked."),
        ]
    else:
        models = [
            ModelAdvice("Logistic Regression",
                        "Start here: a fast, interpretable baseline. Coefficients show which features push towards each class." + balance_tip,
                        "Only learns straight-line boundaries; needs scaled features."),
            ModelAdvice("Random Forest",
                        "Handles non-linear patterns and interactions, needs little tuning, and gives feature importances." + balance_tip,
                        "Bigger and slower than logistic regression; probabilities are less well calibrated."),
            ModelAdvice("Gradient Boosting (HistGradientBoosting, XGBoost, LightGBM)",
                        "Usually the strongest model on tabular data, and handles missing values natively.",
                        "More settings to tune; can overfit a small dataset."),
        ]
    if n_rows < SMALL_DATASET_ROWS:
        models.append(ModelAdvice(
            "SVM or k-Nearest Neighbours",
            "Worth a try on small datasets like this one.",
            "Both need scaled features and get slow on large data.",
        ))
    return models


def _preprocessing_steps(state: GuideState, problem: dict) -> list[str]:
    steps = []
    titles = {f.title for f in state.findings}
    dropped = [c.column for c in state.columns if c.role == "drop"]
    if "Rows with no target" in titles:
        steps.append(f"Drop rows where '{state.target}' is missing.")
    if "Duplicate rows" in titles:
        steps.append("Remove duplicate rows.")
    zero_cols = _zero_columns(state)
    if zero_cols:
        steps.append(f"Replace 0 with NaN in {', '.join(zero_cols)}.")
    if dropped:
        steps.append(f"Drop columns that can't be used as-is: {', '.join(dropped)}.")
    steps.append("Split into train and test sets BEFORE fitting any imputer or scaler"
                 + (", stratified by the target" if problem["type"] != "regression" else "")
                 + ", so the test set stays unseen.")
    if _features(state, "numeric"):
        steps.append("Numeric features: impute missing values with the median, then scale each one as the "
                     "'Encoding & scaling' table says (StandardScaler, RobustScaler for outliers, log first for long tails).")
    if _features(state, "categorical"):
        steps.append("Categorical features: impute with the most frequent value, then encode as the table says "
                     "(one-hot for unordered, ordinal for ordered, target encoding for many values).")
    steps.append("Put these steps and the model in one sklearn Pipeline, so cross-validation and future predictions apply them the same way.")
    return steps


# ---- baselines -------------------------------------------------------------------


def _prepared_frame(state: GuideState) -> tuple[pd.DataFrame, pd.Series]:
    df = state.df.dropna(subset=[state.target]).drop_duplicates()
    zero_cols = _zero_columns(state)
    if zero_cols:
        df = df.copy()
        df[zero_cols] = df[zero_cols].replace(0, np.nan)
    if len(df) > MAX_BASELINE_ROWS:
        df = df.sample(MAX_BASELINE_ROWS, random_state=RANDOM_STATE)
    features = _features(state, "numeric") + _features(state, "categorical")
    X = df[features].copy()
    for col in _features(state, "categorical"):
        X[col] = X[col].astype("object").where(X[col].notna(), np.nan)
    return X, df[state.target]


def run_baselines(state: GuideState, problem: dict) -> dict[str, Any]:
    numeric, categorical = _features(state, "numeric"), _features(state, "categorical")
    if not numeric and not categorical:
        return {"skipped": "No usable feature columns.", "results": []}

    X, y = _prepared_frame(state)
    is_reg = problem["type"] == "regression"
    balanced = None if is_reg or problem["minority_share"] >= IMBALANCE_MEDIUM else "balanced"

    if is_reg:
        candidates = [
            ("Baseline: predict the mean", DummyRegressor()),
            ("Linear Regression (Ridge)", Ridge()),
            ("Random Forest", RandomForestRegressor(n_estimators=200, random_state=RANDOM_STATE, n_jobs=-1)),
            ("Gradient Boosting", HistGradientBoostingRegressor(random_state=RANDOM_STATE)),
        ]
        scoring = {"MAE": "neg_mean_absolute_error", "RMSE": "neg_root_mean_squared_error", "R²": "r2"}
        cv = KFold(CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
        primary, higher_is_better = "MAE", False
    else:
        y = pd.Series(LabelEncoder().fit_transform(y.astype(str)), index=y.index)
        candidates = [
            ("Baseline: always predict the most common class", DummyClassifier(strategy="most_frequent")),
            ("Logistic Regression", LogisticRegression(max_iter=2000, class_weight=balanced)),
            ("Random Forest", RandomForestClassifier(n_estimators=200, random_state=RANDOM_STATE, n_jobs=-1, class_weight=balanced)),
            ("Gradient Boosting", HistGradientBoostingClassifier(random_state=RANDOM_STATE, class_weight=balanced)),
        ]
        min_class = int(y.value_counts().min())
        folds = max(2, min(CV_FOLDS, min_class))
        cv = StratifiedKFold(folds, shuffle=True, random_state=RANDOM_STATE)
        if problem["type"] == "binary_classification":
            scoring = {"ROC-AUC": "roc_auc", "F1": "f1", "Accuracy": "accuracy"}
            primary = "ROC-AUC"
        else:
            scoring = {"Macro F1": "f1_macro", "Accuracy": "accuracy"}
            primary = "Macro F1"
        higher_is_better = True

    results = []
    for name, model in candidates:
        pipe = Pipeline([("prep", build_preprocessor(_transform_plans(state))), ("model", model)])
        started = time.perf_counter()
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                scores = cross_validate(pipe, X, y, cv=cv, scoring=scoring, error_score="raise")
        except Exception as exc:  # noqa: BLE001 — one failing model shouldn't sink the report
            results.append({"model": name, "error": f"{type(exc).__name__}: {exc}"})
            continue
        metrics = {}
        for label in scoring:
            values = scores[f"test_{label}"]
            sign = -1 if scoring[label].startswith("neg_") else 1
            mean = float(np.mean(values)) * sign
            metrics[label] = {"mean": _round(mean), "std": _round(float(np.std(values)))}
        results.append({
            "model": name,
            "metrics": metrics,
            "seconds": round(time.perf_counter() - started, 2),
            "is_reference": name.startswith("Baseline"),
        })

    scored = [r for r in results if "metrics" in r and not r["is_reference"]]
    best = None
    if scored:
        pick = max if higher_is_better else min
        best = pick(scored, key=lambda r: r["metrics"][primary]["mean"])["model"]
    return {
        "primary_metric": primary,
        "higher_is_better": higher_is_better,
        "cv_folds": cv.get_n_splits(),
        "rows_used": int(len(X)),
        "sampled": bool(len(state.df) > MAX_BASELINE_ROWS),
        "results": results,
        "best_model": best,
    }


def _round(value: float) -> float | None:
    return None if math.isnan(value) else round(value, 4)


# ---- starter code ---------------------------------------------------------------


_STARTER_MODELS = {
    "regression": {
        "Linear Regression (Ridge)": ("from sklearn.linear_model import Ridge", "Ridge()"),
        "Random Forest": ("from sklearn.ensemble import RandomForestRegressor", "RandomForestRegressor(n_estimators=200, random_state=42)"),
        "Gradient Boosting": ("from sklearn.ensemble import HistGradientBoostingRegressor", "HistGradientBoostingRegressor(random_state=42)"),
    },
    "classification": {
        "Logistic Regression": ("from sklearn.linear_model import LogisticRegression", "LogisticRegression(max_iter=2000{cw})"),
        "Random Forest": ("from sklearn.ensemble import RandomForestClassifier", "RandomForestClassifier(n_estimators=200, random_state=42{cw})"),
        "Gradient Boosting": ("from sklearn.ensemble import HistGradientBoostingClassifier", "HistGradientBoostingClassifier(random_state=42{cw})"),
    },
}


def starter_code(state: GuideState, problem: dict, best_model: str | None, filename: str) -> str:
    is_reg = problem["type"] == "regression"
    family = "regression" if is_reg else "classification"
    model_name = best_model if best_model in _STARTER_MODELS[family] else next(iter(_STARTER_MODELS[family]))
    import_line, ctor = _STARTER_MODELS[family][model_name]
    imbalanced = not is_reg and problem["minority_share"] < IMBALANCE_MEDIUM
    ctor = ctor.format(cw=", class_weight='balanced'" if imbalanced else "")
    numeric, categorical = _features(state, "numeric"), _features(state, "categorical")
    zero_cols = _zero_columns(state)
    reader = "pd.read_excel" if filename.lower().endswith(".xlsx") else "pd.read_csv"
    prep_import, prep_vars, prep_lines = preprocessor_code(_transform_plans(state))

    if is_reg:
        metric_import = "from sklearn.metrics import mean_absolute_error, r2_score"
        evaluate = (
            "pred = model.predict(X_test)\n"
            "print('MAE:', mean_absolute_error(y_test, pred))\n"
            "print('R2: ', r2_score(y_test, pred))"
        )
        split_extra = ""
    else:
        metric_import = "from sklearn.metrics import classification_report" + (", roc_auc_score" if problem["type"] == "binary_classification" else "")
        evaluate = "print(classification_report(y_test, model.predict(X_test)))"
        if problem["type"] == "binary_classification":
            evaluate += "\nprint('ROC-AUC:', roc_auc_score(y_test, model.predict_proba(X_test)[:, 1]))"
        split_extra = ", stratify=y"

    lines = [
        "import numpy as np",
        "import pandas as pd",
        "from sklearn.compose import ColumnTransformer",
        "from sklearn.impute import SimpleImputer",
        "from sklearn.model_selection import train_test_split",
        "from sklearn.pipeline import Pipeline",
        prep_import,
        metric_import,
        import_line,
        "",
        f"df = {reader}({filename!r})",
        f"df = df.dropna(subset=[{state.target!r}]).drop_duplicates()",
    ]
    if zero_cols:
        lines.append(f"df[{zero_cols!r}] = df[{zero_cols!r}].replace(0, np.nan)  # 0 means 'missing' here")
    lines += [
        "",
        *prep_vars,
        f"X = df[{numeric + categorical!r}]",
        f"y = df[{state.target!r}]",
        "",
        f"X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42{split_extra})",
        "",
        *prep_lines,
        f"model = Pipeline([('prep', prep), ('model', {ctor})])",
        "model.fit(X_train, y_train)",
        "",
        evaluate,
    ]
    return "\n".join(lines) + "\n"


# ---- entry point -----------------------------------------------------------------


def build_guide(df: pd.DataFrame, target: str | None = None, filename: str = "data.csv",
                with_baselines: bool = True) -> dict[str, Any]:
    if df.empty or len(df.columns) < 2:
        raise GuideError("The dataset needs at least 2 columns and some rows.")
    target = target or guess_target(df)
    if target not in df.columns:
        raise GuideError(f"Column '{target}' does not exist.")

    state = GuideState(df=df, target=target)
    problem = detect_problem(df[target].rename(target))
    _plan_columns(state, problem)
    _run_checks(state, problem)
    _plan_transforms(state)
    baselines = run_baselines(state, problem) if with_baselines else None
    best = baselines.get("best_model") if baselines else None

    return {
        "target": target,
        "suggested_target": guess_target(df),
        "candidate_targets": [str(c) for c in df.columns if not _is_identifier(df[c], len(df))],
        "rows": int(len(df)),
        "problem": problem,
        "columns": [asdict(c) for c in state.columns],
        "findings": [asdict(f) for f in state.findings],
        "preprocessing": _preprocessing_steps(state, problem),
        "encoding": _encoding_report(state),
        "metric": _metric(problem),
        "models": [asdict(m) for m in _models(problem, state)],
        "baselines": baselines,
        "starter_code": starter_code(state, problem, best, filename),
    }
