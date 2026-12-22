"""
chat_router.py — Decide what kind of question the chat received, and keep
the chat on topic.

The chat answers two kinds of things and nothing else:
  1. questions about the uploaded dataset, and
  2. machine-learning / statistics questions.

Routes:
  model_advice     "which model should I use?"          -> ML Guide (baselines)
  encoding_advice  "which encoder / scaler for City?"   -> ML Guide encoding table
  cleaning_advice  "how should I fill missing Age?"     -> clean advisor
  concept          "what is the median?"                -> built-in notes, else the
                                                           local model as an ML tutor
  data             "average Glucose by Outcome"         -> NL-Query engine
  off_topic        "write me a poem"                    -> polite refusal

Most questions are routed by rules (columns named, phrasing, known ML terms),
so they cost no LLM call. Only questions the rules can't place go to one
classifier call, which also writes the answer when it is an ML concept.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Literal

import pandas as pd
from langchain_core.messages import HumanMessage, SystemMessage

from app.core.guide_explainer import is_modelling_question, target_from_question
from app.core.ml_knowledge import match_topics

Route = Literal["model_advice", "encoding_advice", "cleaning_advice", "concept", "data", "off_topic"]

CONCEPT_PHRASE = re.compile(
    r"^\s*(what\s+(is|are|'s|does|do)\b|what's\b|whats\b|explain\b|define\b|definition of\b|meaning of\b|"
    r"(the\s+)?differences?\s+between\b|difference\b|compare\b|why\s+(do|does|is|are|should|would)\b|"
    r"how\s+(does|do)\s+(a|an|the)?\s*\w+\s+work|tell me about\b|teach me\b|when\s+(to|should|do|would)\b|"
    r"is\s+it\s+(better|ok|okay|good)\b|can you explain\b)",
    re.IGNORECASE,
)
ADVICE_PHRASE = re.compile(
    r"\b(should i|shall i|which|recommend\w*|suggest\w*|best|better|how (do|can|should|to) i|how to|what to)\b",
    re.IGNORECASE,
)
ENCODING_TOPIC = re.compile(
    r"\b(encod\w*|one[- ]?hot|ordinal|dummies|scal(e|er|ers|ing)|normali[sz]\w*|standardi[sz]\w*|transform\w*)\b",
    re.IGNORECASE,
)
CLEANING_TOPIC = re.compile(
    r"\b(missing|null|nulls|nan|nans|empty|impute\w*|imputation|fill\w*|clean\w*|blank)\b",
    re.IGNORECASE,
)
FILL_CHOICE = re.compile(r"\b(mean|median|mode|average)\b.*\b(or|vs|versus)\b|\b(mean|median|mode)\b", re.IGNORECASE)
DATASET_WORDS = re.compile(
    r"\b(this|my|the|our)\s+(data|dataset|data set|table|file|csv|sheet)\b|\b(rows?|columns?|records?|entries)\b",
    re.IGNORECASE,
)

OFF_TOPIC_REPLY = (
    "I can only help with your dataset and with machine learning or statistics. Try a question about your data "
    "(\"average Glucose by Outcome\"), what to do with it (\"which model should I use?\", \"how should I fill missing values?\"), "
    "or an ML concept (\"what is overfitting?\")."
)

CLASSIFY_PROMPT = """You are the gatekeeper and tutor of a data-analysis app for machine-learning beginners.
The user has uploaded a dataset with these columns: {columns}

Decide what the user's message is:
- "data": a question to answer by computing on the uploaded dataset (counts, averages, filters, groups, top values...).
- "concept": a general question about machine learning, statistics, data science, data cleaning, feature engineering,
  model evaluation, or Python / pandas / scikit-learn for data work.
- "off_topic": anything else (general knowledge, coding unrelated to data, chit-chat, writing, maths homework unrelated to data...).

Reply with ONLY a JSON object:
{{"kind": "data" | "concept" | "off_topic",
  "answer": "for concept only: a clear, correct answer for a beginner, under 150 words, plain text, one short concrete example; empty otherwise"}}"""


@dataclass
class Decision:
    route: Route
    columns: list[str] = field(default_factory=list)
    topics: list = field(default_factory=list)
    llm_answer: str | None = None


def _tokens(text: str) -> str:
    return " " + re.sub(r"[^a-z0-9]+", " ", text.lower()).strip() + " "


def mentioned_columns(question: str, columns: list[str]) -> list[str]:
    """Dataset columns the question names, as whole words. 'BloodPressure',
    'blood_pressure' and 'blood pressure' all match."""
    text = _tokens(question)
    words = set(text.split())
    found = []
    for col in columns:
        spaced = _tokens(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(col))).strip()
        if spaced and (f" {spaced} " in text or spaced.replace(" ", "") in words):
            found.append(str(col))
    return found


def route_by_rules(question: str, columns: list[str]) -> Decision | None:
    cols = mentioned_columns(question, columns)
    about_data = bool(cols) or bool(DATASET_WORDS.search(question))
    concept_phrase = bool(CONCEPT_PHRASE.search(question))
    advice_phrase = bool(ADVICE_PHRASE.search(question))
    topics = match_topics(question)

    # "What is a random forest model?" is a concept, not a request for advice.
    if concept_phrase and not about_data and topics:
        return Decision("concept", cols, topics)
    if is_modelling_question(question) and not (concept_phrase and not about_data):
        return Decision("model_advice", cols)
    if ENCODING_TOPIC.search(question) and (advice_phrase or about_data) and not (concept_phrase and not about_data):
        return Decision("encoding_advice", cols)
    if CLEANING_TOPIC.search(question) and (advice_phrase or cols) and not (concept_phrase and not about_data):
        return Decision("cleaning_advice", cols)
    # "Should I use mean or median for BloodPressure?" asks which to apply.
    if cols and advice_phrase and FILL_CHOICE.search(question):
        return Decision("cleaning_advice", cols)
    if cols or DATASET_WORDS.search(question):
        return Decision("data", cols)
    if topics:
        return Decision("concept", cols, topics)
    return None


def classify_with_llm(question: str, columns: list[str], llm) -> Decision:
    messages = [
        SystemMessage(content=CLASSIFY_PROMPT.format(columns=", ".join(columns))),
        HumanMessage(content=question),
    ]
    try:
        raw = llm.invoke(messages).content
        data = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:  # noqa: BLE001 — unsure? treat it as a data question
        return Decision("data")
    kind = data.get("kind")
    if kind == "concept" and str(data.get("answer") or "").strip():
        return Decision("concept", llm_answer=str(data["answer"]).strip())
    if kind == "off_topic":
        return Decision("off_topic")
    return Decision("data")


def route_question(question: str, df: pd.DataFrame, llm_factory) -> Decision:
    columns = [str(c) for c in df.columns]
    decision = route_by_rules(question, columns)
    if decision is not None:
        return decision
    return classify_with_llm(question, columns, llm_factory())


# ---- advice answers built from the guide / clean advisor ------------------------

PREDICT_WORDS = re.compile(r"\b(predict\w*|target|detect\w*|classify\w*|forecast\w*|estimat\w*)\b(?P<rest>.*)", re.IGNORECASE)


def predicted_column(question: str, columns: list[str]) -> str | None:
    """The column named after 'predict' / 'target' / 'detect'..., if any. In
    'which encoder should I use for City?' City is a feature, not the target."""
    m = PREDICT_WORDS.search(question)
    return target_from_question(m.group("rest"), columns) if m else None


def encoding_answer(report: dict[str, Any], columns: list[str]) -> tuple[str, dict[str, Any] | None]:
    rows = report.get("encoding", {}).get("columns", [])
    picked = [r for r in rows if r["column"] in columns] or rows
    if not picked:
        return "There are no feature columns to encode or scale.", None
    by_kind: dict[str, list[str]] = {}
    for r in picked:
        by_kind.setdefault(r["transform"], []).append(r["column"])
    summary = "; ".join(f"{t}: {', '.join(c)}" for t, c in by_kind.items())
    text = f"For predicting '{report['target']}': {summary}. {report['encoding']['note']}"
    table = {
        "columns": ["Column", "Use", "Why"],
        "rows": [[r["column"], r["transform"], r["why"]] for r in picked],
        "total_rows": len(picked),
        "truncated": False,
    }
    return text, table


METHOD_LABELS = {
    "mean": "fill with the mean", "median": "fill with the median", "knn": "KNN imputation",
    "mode": "fill with the most common value", "constant": "fill with a constant", "drop_rows": "drop those rows",
    "zeros_to_nan": "mark zeros as missing", "drop_column": "drop the column",
}


def cleaning_answer(suggestions: list[dict[str, Any]], columns: list[str],
                    df: pd.DataFrame | None = None) -> tuple[str, dict[str, Any] | None]:
    picked = [s for s in suggestions if s["column"] in columns] if columns else suggestions
    if not picked:
        if len(columns) == 1 and df is not None and pd.api.types.is_numeric_dtype(df[columns[0]]):
            s = df[columns[0]].dropna()
            skewed = abs(float(s.skew())) > 1 if len(s) > 2 else False
            pick = "median" if skewed else "mean"
            return (f"'{columns[0]}' has no missing values, so nothing needs filling. As a typical value: mean {s.mean():.4g}, "
                    f"median {s.median():.4g}, skew {s.skew():.2f}. Use the {pick}"
                    + (": the values are skewed, so the mean is pulled by extremes." if skewed else ": the values are fairly symmetric."), None)
        if columns:
            return f"{', '.join(columns)} has no missing values or placeholder zeros, so nothing needs filling.", None
        return "No column has missing values or placeholder zeros, so there is nothing to fill.", None

    def label(s):
        rec = s["recommended"]
        text = METHOD_LABELS.get(rec["method"], rec["method"])
        return f"{text} ('{rec['value']}')" if rec.get("value") else text

    if len(picked) == 1:
        s = picked[0]
        text = f"'{s['column']}': {label(s)}. {s['recommended']['why']} Apply it in the Clean panel, where the other options are listed too."
    else:
        text = (f"{len(picked)} columns need attention. The table gives the suggested method for each; apply them in the Clean panel "
                "(placeholder zeros first, then the fills).")
    table = {
        "columns": ["Column", "Missing", "Suggested", "Why"],
        "rows": [[s["column"], s["missing_count"] or f"{s['zero_count']} zeros", label(s), s["recommended"]["why"]] for s in picked],
        "total_rows": len(picked),
        "truncated": False,
    }
    return text, table
