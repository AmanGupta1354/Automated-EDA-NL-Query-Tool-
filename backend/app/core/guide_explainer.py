"""
guide_explainer.py — Turns an ML Guide report into plain English for a
beginner, and answers "which model should I use?" questions from NL-Query.

The LLM only rephrases facts already computed by ml_guide.py; the prompt
hands it those facts and forbids new numbers. If the model is not
available, summarize_guide() still gives a deterministic summary.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from typing import Any

from langchain_core.messages import HumanMessage

from app.core.llm import LLMUnavailableError, build_chat_model

EXPLAIN_PROMPT = """You are a patient mentor explaining a dataset analysis to someone new to machine learning.

Below are FACTS computed from their dataset. Use only these facts. Do not invent numbers,
columns or results that are not in the facts.

FACTS:
{facts}

Write 4 short sections with these exact headings:
**What kind of problem this is**
**What to fix in the data first**
**Which model to start with, and why**
**How to judge the model**

Plain language, short sentences, explain any jargon in a few words. 200-300 words total.
"""

MODELLING_INTENT = re.compile(
    r"\b(which|what|best|recommend|suggest|choose|good|right|should)\b[^?]*"
    r"\b(model|models|algorithm|algorithms|classifier|regressor|ml|machine learning|approach)\b"
    r"|\bhow (do|can|should|would) i (predict|train|model|classify|build)\b"
    r"|\bwhat should i do\b|\bwhere (do|should) i start\b",
    re.IGNORECASE,
)


def is_modelling_question(question: str) -> bool:
    """'Which model should I use to predict Outcome?' asks for advice,
    not for a pandas computation, so it goes to the ML Guide."""
    return bool(MODELLING_INTENT.search(question))


def target_from_question(question: str, columns: list[str]) -> str | None:
    """The column the question wants to predict, if it names one.
    Longest names first, so 'SalePrice' wins over 'Price'."""
    text = question.lower()
    for col in sorted(columns, key=len, reverse=True):
        if re.search(rf"(?<![a-z0-9]){re.escape(col.lower())}(?![a-z0-9])", text):
            return col
    return None


def _facts(report: dict[str, Any]) -> dict[str, Any]:
    baselines = report.get("baselines") or {}
    return {
        "target": report["target"],
        "rows": report["rows"],
        "problem": report["problem"]["label"],
        "class_balance": report["problem"].get("class_balance"),
        "issues": [f"[{f['severity']}] {f['title']}: {f['detail']} -> {f['action']}" for f in report["findings"]],
        "columns_dropped": [f"{c['column']}: {c['reason']}" for c in report["columns"] if c["role"] == "drop"],
        "preprocessing_steps": report["preprocessing"],
        "metric": report["metric"],
        "recommended_models": [f"{m['name']}: {m['why']}" for m in report["models"]],
        "cross_validated_scores": [
            {"model": r["model"], **{k: v["mean"] for k, v in r.get("metrics", {}).items()}}
            for r in baselines.get("results", [])
        ],
        "best_model": baselines.get("best_model"),
    }


def _explain_messages(report: dict[str, Any]) -> list:
    prompt = EXPLAIN_PROMPT.format(facts=json.dumps(_facts(report), indent=2, default=str))
    return [HumanMessage(content=prompt)]


def explain_report(report: dict[str, Any], llm=None, engine: str = "cloud") -> str:
    llm = llm or build_chat_model(engine, json_mode=False, temperature=0.2)
    try:
        reply = llm.invoke(_explain_messages(report))
    except (ConnectionError, OSError) as exc:
        raise LLMUnavailableError("Could not reach the local model. Make sure the Ollama app is running.") from exc
    return (reply.content if hasattr(reply, "content") else str(reply)).strip()


def stream_explanation(report: dict[str, Any], llm=None, engine: str = "cloud") -> Iterator[str]:
    """Yield the explanation as it is generated. A local model takes a
    minute or more for ~300 words; streaming lets the reader start at once."""
    llm = llm or build_chat_model(engine, json_mode=False, temperature=0.2)
    for chunk in llm.stream(_explain_messages(report)):
        text = chunk.content if hasattr(chunk, "content") else str(chunk)
        if text:
            yield text


def summarize_guide(report: dict[str, Any]) -> str:
    """Deterministic short answer for NL-Query: no LLM call needed."""
    problem = report["problem"]
    baselines = report.get("baselines") or {}
    first_model = report["models"][0]["name"]
    parts = [
        f"'{report['target']}' is the target, so this is {problem['label'].lower()}.",
        f"Start with {first_model} as a simple, explainable baseline.",
    ]
    best = baselines.get("best_model")
    metric = baselines.get("primary_metric")
    if best and metric:
        score = next(
            (r["metrics"][metric]["mean"] for r in baselines["results"] if r["model"] == best and "metrics" in r),
            None,
        )
        if score is not None:
            parts.append(
                f"On your data, {best} scored best in {baselines['cv_folds']}-fold cross-validation "
                f"({metric} {score:.3f})."
            )
    grouped: dict[str, list[str]] = {}
    for f in report["findings"]:
        if f["severity"] == "high":
            columns = grouped.setdefault(f["title"].lower(), [])
            if f.get("column"):
                columns.append(f["column"])
    if grouped:
        issues = [f"{title} ({', '.join(cols)})" if cols else title for title, cols in grouped.items()]
        parts.append("Fix first: " + "; ".join(issues) + ".")
    parts.append(f"Judge models by {report['metric']['primary']}. See the ML Guide panel for the full plan and starter code.")
    return " ".join(parts)


def baseline_table(report: dict[str, Any]) -> dict[str, Any] | None:
    baselines = report.get("baselines") or {}
    results = [r for r in baselines.get("results", []) if "metrics" in r]
    if not results:
        return None
    metrics = list(results[0]["metrics"])
    return {
        "columns": ["model", *metrics],
        "rows": [[r["model"], *(r["metrics"][m]["mean"] for m in metrics)] for r in results],
        "total_rows": len(results),
        "truncated": False,
    }
