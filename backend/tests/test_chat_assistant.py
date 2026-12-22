"""Chat assistant tests: routing, built-in ML notes, the LLM gatekeeper,
cleaning suggestions, and encoder / scaler choices. No Ollama needed."""

import numpy as np
import pandas as pd
import pytest

from app.core.chat_router import (
    classify_with_llm,
    cleaning_answer,
    mentioned_columns,
    route_by_rules,
)
from app.core.clean_advisor import suggest_cleaning
from app.core.cleaning import apply_cleaning_method
from app.core.feature_plan import categorical_transform, numeric_transform
from app.core.ml_guide import build_guide
from app.core.ml_knowledge import TOPICS, answer_concept, match_topics

COLS = ["Pregnancies", "Glucose", "BloodPressure", "Insulin", "Age", "Outcome", "City"]
rng = np.random.default_rng(1)


@pytest.fixture
def patients() -> pd.DataFrame:
    n = 400
    age = rng.gamma(2.5, 10, n).round() + 20
    df = pd.DataFrame({
        "Glucose": rng.normal(120, 25, n).clip(44, 199).round(),
        "Insulin": rng.lognormal(4.8, 0.6, n).round(),
        "Age": age,
        "Weight": (age * 1.2 + rng.normal(0, 4, n)).round(1),
        "Risk": rng.choice(["Low", "Medium", "High"], n),
        "City": rng.choice([f"c{i}" for i in range(30)], n),
        "Smoker": rng.choice(["yes", "no"], n),
        "Job": rng.choice(["a", "b", "c"], n).astype(object),
        "Outcome": rng.integers(0, 2, n),
    })
    df.loc[rng.random(n) < 0.15, "Glucose"] = 0          # placeholder zeros
    df.loc[rng.random(n) < 0.10, "Weight"] = np.nan      # related to Age -> knn
    df.loc[rng.random(n) < 0.30, "Job"] = None           # lots missing -> 'Unknown'
    df.loc[rng.random(n) < 0.08, "Insulin"] = np.nan     # skewed -> median
    return df


# ---- routing -----------------------------------------------------------------


@pytest.mark.parametrize("question,route", [
    ("what is mean", "concept"),
    ("what is the mean of Age", "data"),
    ("average glucose by outcome", "data"),
    ("how many rows", "data"),
    ("which ml model should be used to detect outcome", "model_advice"),
    ("what should i do with this dataset", "model_advice"),
    ("what is a random forest model", "concept"),
    ("which encoder should I use for City", "encoding_advice"),
    ("which scaler should i use", "encoding_advice"),
    ("how should I fill missing values in Insulin", "cleaning_advice"),
    ("how to handle missing values", "cleaning_advice"),
    ("should I use mean or median for blood pressure", "cleaning_advice"),
    ("explain one hot encoding", "concept"),
    ("difference between standardscaler and minmaxscaler", "concept"),
])
def test_rule_routes(question, route):
    assert route_by_rules(question, COLS).route == route


@pytest.mark.parametrize("question", ["write me a poem", "who won the cricket world cup", "what does this mean"])
def test_unplaceable_questions_go_to_the_llm(question):
    assert route_by_rules(question, COLS) is None


def test_column_mentions_handle_spacing_and_case():
    assert mentioned_columns("avg blood pressure for age > 50", COLS) == ["BloodPressure", "Age"]
    assert mentioned_columns("bloodpressure please", COLS) == ["BloodPressure"]
    assert mentioned_columns("the average height", COLS) == []  # 'average' is not 'Age'


def test_llm_gatekeeper(fake_llm):
    assert classify_with_llm("write a poem", COLS, fake_llm('{"kind": "off_topic", "answer": ""}')).route == "off_topic"
    d = classify_with_llm("what is gradient descent", COLS, fake_llm('{"kind": "concept", "answer": "An optimiser."}'))
    assert (d.route, d.llm_answer) == ("concept", "An optimiser.")
    assert classify_with_llm("patients over 50", COLS, fake_llm('{"kind": "data", "answer": ""}')).route == "data"
    assert classify_with_llm("x", COLS, fake_llm("not json")).route == "data"  # unsure -> try the data engine


# ---- built-in notes --------------------------------------------------------------


def test_topic_matching():
    assert [t.id for t in match_topics("what is the mean squared error")] == ["regression_metrics"]
    assert [t.id for t in match_topics("label vs one-hot encoding")] == ["label_encoding", "one_hot"]
    assert [t.id for t in match_topics("standard vs robust scaler")] == ["standard_scaler", "robust_scaler"]
    assert match_topics("what does this mean") == []


def test_every_note_and_example_works(patients):
    assert len({t.id for t in TOPICS}) == len(TOPICS)
    for t in TOPICS:
        note = answer_concept([t], patients)
        assert note["answer"].startswith(t.answer)
        for title in note["related"]:
            assert any(x.title == title for x in TOPICS)


def test_examples_use_the_users_data(patients):
    note = answer_concept(match_topics("what is the median"), patients)
    assert "In your data:" in note["answer"]


# ---- cleaning suggestions ----------------------------------------------------------


def test_suggestions_pick_a_method_per_column(patients):
    rec = {s["column"]: s["recommended"] for s in suggest_cleaning(patients)}
    assert rec["Glucose"]["method"] == "zeros_to_nan"
    assert rec["Weight"]["method"] == "knn"
    assert rec["Insulin"]["method"] == "median"
    assert rec["Job"] == {"method": "constant", "value": "Unknown", "why": rec["Job"]["why"]}
    assert "Age" not in rec  # nothing to fix
    first = suggest_cleaning(patients)[0]
    assert first["recommended"]["method"] == "zeros_to_nan"  # placeholders come first
    assert all(a["method"] != first["recommended"]["method"] for a in first["alternatives"])


def test_zeros_to_nan_then_impute(patients):
    zeros = int((patients["Glucose"] == 0).sum())
    result = apply_cleaning_method(patients, "Glucose", "zeros_to_nan")
    assert result.affected_rows == zeros
    assert int(result.df["Glucose"].isna().sum()) == zeros
    rec = {s["column"]: s["recommended"]["method"] for s in suggest_cleaning(result.df)}
    assert rec["Glucose"] in {"mean", "median", "knn"}


def test_drop_column_and_mostly_missing():
    df = pd.DataFrame({"a": [1, 2, 3, 4, 5], "b": [None, None, None, None, 1.0]})
    assert suggest_cleaning(df)[0]["recommended"]["method"] == "drop_column"
    out = apply_cleaning_method(df, "b", "drop_column")
    assert list(out.df.columns) == ["a"]


def test_suggest_route_and_new_methods_over_http(client, patients):
    dataset_id = client.post("/upload", files={"file": ("p.csv", patients.to_csv(index=False).encode())}).json()["dataset_id"]
    body = client.get(f"/clean/suggest/{dataset_id}").json()
    assert body["suggestions"][0]["column"] == "Glucose"
    applied = client.post(f"/clean/apply/{dataset_id}", json={"column": "Glucose", "method": "zeros_to_nan"}).json()
    assert applied["applied"]["affected_rows"] > 0
    cols = {s["column"]: s["recommended"]["method"] for s in client.get(f"/clean/suggest/{dataset_id}").json()["suggestions"]}
    assert cols["Glucose"] != "zeros_to_nan"


def test_cleaning_answer_for_a_column_without_gaps(patients):
    text, table = cleaning_answer(suggest_cleaning(patients), ["Age"], patients)
    assert "no missing values" in text and table is None


# ---- encoders and scalers -----------------------------------------------------------


def test_scaler_choice():
    assert numeric_transform(pd.Series(rng.normal(0, 1, 500))).group == "standard"
    assert numeric_transform(pd.Series(rng.lognormal(0, 1, 500))).group == "log"
    assert numeric_transform(pd.Series([0, 1] * 50)).group == "passthrough"
    with_outliers = pd.Series(np.r_[rng.normal(0, 1, 450), rng.normal(0, 1, 50) * 20 - 0])
    assert numeric_transform(with_outliers).group == "robust"


def test_encoder_choice():
    assert categorical_transform(pd.Series(["yes", "no"] * 5)).group == "onehot"
    ordinal = categorical_transform(pd.Series(["High", "low", "Medium"] * 3))
    assert ordinal.group == "ordinal" and ordinal.categories == ["low", "Medium", "High"]
    assert categorical_transform(pd.Series(list("abcde") * 4)).group == "onehot"
    assert categorical_transform(pd.Series([f"c{i}" for i in range(30)] * 3)).group == "target"


def test_guide_reports_and_uses_the_encoding_plan(patients):
    report = build_guide(patients, "Outcome", with_baselines=True)
    plan = {r["column"]: r["group"] for r in report["encoding"]["columns"]}
    assert plan["Risk"] == "ordinal" and plan["City"] == "target" and plan["Smoker"] == "onehot"
    assert plan["Insulin"] == "log"
    assert all("metrics" in r for r in report["baselines"]["results"])  # every encoder fits in CV
    assert "TargetEncoder" in report["starter_code"] and "OrdinalEncoder" in report["starter_code"]


def test_chat_routes_over_http(client, patients):
    dataset_id = client.post("/upload", files={"file": ("p.csv", patients.to_csv(index=False).encode())}).json()["dataset_id"]

    def ask(q):
        return client.post(f"/query/{dataset_id}", json={"question": q}).json()

    concept = ask("what is overfitting")
    assert concept["result_type"] == "concept" and concept["related"]
    enc = ask("which encoder should I use for City")
    assert enc["result_type"] == "advice" and enc["table"]["rows"][0][:2] == ["City", "TargetEncoder"]
    clean = ask("how should I fill missing values in Job")
    assert clean["result_type"] == "advice" and "Unknown" in clean["answer"]
