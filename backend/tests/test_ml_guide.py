"""ML Guide tests: problem detection, data checks, baselines, starter
code, and routing of modelling questions from NL-Query."""

import numpy as np
import pandas as pd
import pytest

from app.core.guide_explainer import is_modelling_question, summarize_guide, target_from_question
from app.core.ml_guide import GuideError, build_guide, detect_problem, guess_target

rng = np.random.default_rng(0)


@pytest.fixture
def diabetes_df() -> pd.DataFrame:
    n = 300
    glucose = rng.normal(120, 30, n).clip(44, 199).round()
    bmi = rng.normal(32, 7, n).clip(18.2, 60).round(1)
    outcome = (rng.random(n) < 1 / (1 + np.exp(-(-8 + 0.05 * glucose + 0.05 * bmi)))).astype(int)
    df = pd.DataFrame({
        "PatientId": np.arange(1000, 1000 + n),
        "Pregnancies": rng.poisson(3, n),
        "Glucose": glucose,
        "BMI": bmi,
        "Clinic": rng.choice(["north", "south", "east"], n),
        "Outcome": outcome,
    })
    df.loc[rng.random(n) < 0.1, "Glucose"] = 0  # zeros that mean "missing"
    return df


def _titles(report):
    return {(f["title"], f.get("column")) for f in report["findings"]}


def test_target_guess_and_problem_type(diabetes_df):
    assert guess_target(diabetes_df) == "Outcome"
    report = build_guide(diabetes_df, with_baselines=False)
    assert report["problem"]["type"] == "binary_classification"
    assert sum(c["count"] for c in report["problem"]["class_balance"]) == len(diabetes_df)


def test_regression_and_multiclass_detection():
    assert detect_problem(pd.Series(np.linspace(0, 100, 50), name="price"))["type"] == "regression"
    assert detect_problem(pd.Series([1, 2, 3] * 10, name="grade"))["type"] == "multiclass_classification"
    assert detect_problem(pd.Series(["a", "b"] * 10, name="y"))["type"] == "binary_classification"
    with pytest.raises(GuideError):
        detect_problem(pd.Series([1] * 10, name="constant"))


def test_column_roles(diabetes_df):
    roles = {c["column"]: c["role"] for c in build_guide(diabetes_df, with_baselines=False)["columns"]}
    assert roles["PatientId"] == "drop"  # identifier
    assert roles["Glucose"] == "numeric"
    assert roles["Clinic"] == "categorical"
    assert "Outcome" not in roles


def test_zero_placeholders_are_flagged_but_real_zeros_are_not(diabetes_df):
    titles = _titles(build_guide(diabetes_df, with_baselines=False))
    assert ("Zeros that probably mean 'missing'", "Glucose") in titles
    # 0 pregnancies is a real value: 0, 1, 2, 3 ... with no gap
    assert ("Zeros that probably mean 'missing'", "Pregnancies") not in titles


def test_leakage_and_imbalance_are_flagged():
    n = 200
    y = (np.arange(n) % 10 == 0).astype(int)  # 10% positive
    df = pd.DataFrame({"x": rng.normal(size=n), "leak": y * 5.0 + rng.normal(0, 0.01, n), "target": y})
    report = build_guide(df, "target", with_baselines=False)
    titles = {t for t, _ in _titles(report)}
    assert "Possible target leakage" in titles
    assert "Imbalanced classes" in titles
    # Flagged for the user to judge, not silently dropped.
    assert {c["column"]: c["role"] for c in report["columns"]}["leak"] == "numeric"


def test_baselines_beat_the_dummy_and_pick_a_best_model(diabetes_df):
    baselines = build_guide(diabetes_df)["baselines"]
    scores = {r["model"]: r["metrics"]["ROC-AUC"]["mean"] for r in baselines["results"] if "metrics" in r}
    dummy = next(v for k, v in scores.items() if k.startswith("Baseline"))
    assert dummy == pytest.approx(0.5)
    assert baselines["best_model"] in scores
    assert scores[baselines["best_model"]] > dummy


def test_regression_baselines():
    n = 200
    x = rng.normal(size=n)
    df = pd.DataFrame({"x": x, "noise": rng.normal(size=n), "price": 3 * x + rng.normal(0, 0.1, n) + 50})
    baselines = build_guide(df, "price")["baselines"]
    assert baselines["primary_metric"] == "MAE"
    assert baselines["higher_is_better"] is False
    ridge = next(r for r in baselines["results"] if r["model"].startswith("Linear"))
    assert ridge["metrics"]["R²"]["mean"] > 0.9


def test_starter_code_runs(diabetes_df, tmp_path):
    path = tmp_path / "diabetes.csv"
    diabetes_df.to_csv(path, index=False)
    code = build_guide(diabetes_df, filename=str(path))["starter_code"]
    assert "replace(0, np.nan)" in code
    exec(compile(code, "starter", "exec"), {})  # noqa: S102 — our own generated script


def test_unknown_target(diabetes_df):
    with pytest.raises(GuideError):
        build_guide(diabetes_df, "nope")


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("which ml model should be used to detect outcome and other column as input", True),
        ("What is the best algorithm for this data?", True),
        ("how do I predict churn", True),
        ("what should I do with this dataset?", True),
        ("What is the average glucose?", False),
        ("How many rows have missing values?", False),
    ],
)
def test_modelling_intent(question, expected):
    assert is_modelling_question(question) is expected


def test_target_from_question():
    cols = ["Price", "SalePrice", "Outcome"]
    assert target_from_question("which model to predict outcome", cols) == "Outcome"
    assert target_from_question("best model for SalePrice?", cols) == "SalePrice"
    assert target_from_question("which model?", cols) is None


def test_modelling_question_routes_to_guide(client, diabetes_df):
    dataset_id = client.post(
        "/upload", files={"file": ("diabetes.csv", diabetes_df.to_csv(index=False).encode())}
    ).json()["dataset_id"]
    body = client.post(
        f"/query/{dataset_id}",
        json={"question": "which ml model should be used to detect outcome and other column as input"},
    ).json()
    assert body["result_type"] == "guide"
    assert "'Outcome' is the target" in body["answer"]
    assert body["table"]["columns"][0] == "model"

    guide = client.post(f"/guide/{dataset_id}", json={"target": "Outcome"}).json()
    assert guide["problem"]["type"] == "binary_classification"
    assert client.post(f"/guide/{dataset_id}", json={"target": "nope"}).json()["error"] == "invalid_target"


def test_summary_mentions_fixes(diabetes_df):
    summary = summarize_guide(build_guide(diabetes_df))
    assert "zeros that probably mean 'missing' (Glucose)" in summary  # grouped by issue
    assert "ROC-AUC" in summary
