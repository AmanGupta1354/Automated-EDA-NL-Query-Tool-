"""
run_eval.py — Score the NL-Query engine against a fixed question set
with known answers, using the real local model.

    cd backend
    python -m evals.run_eval                       # default model from config
    python -m evals.run_eval --engine local          # the local fallback
    CLOUD_MODEL=<id> python -m evals.run_eval       # another cloud model

Each case checks the engine's structured output (the executed code's
result), not the model's wording. "unanswerable" cases check that the
engine refuses instead of answering with a stand-in column.
"""

from __future__ import annotations

import argparse
import statistics
import time
from dataclasses import dataclass
from typing import Any, Callable

import pandas as pd

from app.config import CLOUD_MODEL, NL_QUERY_MODEL
from app.core.llm import build_chat_model, warmup_model
from app.core.nl_query_agent import QueryAnswer, answer_question

TOLERANCE = 0.01


def dataset() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "pclass": [1, 1, 2, 2, 3, 3, 3, 1, 2, 3],
            "sex": ["female", "male", "female", "male", "male", "female", "male", "female", "male", "female"],
            "fare": [80.0, 100.0, 20.0, 30.0, 7.0, 8.0, 9.0, 120.5, 13.0, 7.75],
            "age": [38, 35, None, 27, 22, None, 4, 49, 31, 19],
            "survived": [1, 0, 1, 0, 0, 1, 0, 1, 0, 1],
            "embarked": ["C", "S", "S", "Q", "S", "S", None, "C", "S", "Q"],
        }
    )


def number(expected: float) -> Callable[[QueryAnswer], bool]:
    def check(a: QueryAnswer) -> bool:
        if a.result_type == "number":
            return abs(float(a.answer.replace(",", "")) - expected) <= TOLERANCE
        # A one-cell table holding the right number is also correct.
        if a.result_type == "table" and a.table and len(a.table["rows"]) == 1:
            return any(
                isinstance(v, (int, float)) and abs(v - expected) <= TOLERANCE
                for v in a.table["rows"][0]
            )
        return False

    return check


def mapping(expected: dict[Any, float]) -> Callable[[QueryAnswer], bool]:
    """A table whose rows map each key to the expected value."""

    def check(a: QueryAnswer) -> bool:
        if a.result_type != "table" or not a.table:
            return False
        got = {}
        for row in a.table["rows"]:
            if len(row) >= 2 and isinstance(row[-1], (int, float)):
                got[str(row[0])] = row[-1]
        return set(got) == {str(k) for k in expected} and all(
            abs(got[str(k)] - v) <= TOLERANCE for k, v in expected.items()
        )

    return check


def text_or_number(expected: str) -> Callable[[QueryAnswer], bool]:
    def check(a: QueryAnswer) -> bool:
        if a.result_type in ("text", "number") and a.answer.strip().lower() == expected.lower():
            return True
        return bool(a.table) and any(str(c).lower() == expected.lower() for r in a.table["rows"] for c in r)

    return check


def unanswerable(a: QueryAnswer) -> bool:
    return a.result_type == "unanswerable"


@dataclass
class Case:
    question: str
    check: Callable[[QueryAnswer], bool]
    category: str


CASES = [
    Case("How many rows are there?", number(10), "table facts"),
    Case("How many missing values are in age?", number(2), "table facts"),
    Case("Which column has the most missing values?", text_or_number("age"), "table facts"),
    Case("What is the maximum fare?", number(120.5), "aggregation"),
    Case("What is the average age?", number(28.125), "aggregation"),
    Case("How many passengers are older than 30?", number(4), "filtering"),
    Case("How many women survived?", number(5), "filtering"),
    Case("What is the average fare by pclass?", mapping({1: 100.1667, 2: 21.0, 3: 7.9375}), "grouping"),
    Case("What is the survival rate by sex?", mapping({"female": 1.0, "male": 0.0}), "grouping"),
    Case("How many passengers embarked at each port?", mapping({"C": 2, "S": 5, "Q": 2}), "grouping"),
    Case("Which passenger class paid the highest average fare?", text_or_number("1"), "grouping"),
    Case("What is the average ticket price by gender?", mapping({"female": 47.25, "male": 31.8}), "synonyms"),
    Case("How many travellers were in each class?", mapping({1: 3, 2: 3, 3: 4}), "synonyms"),
    Case("What is the average salary?", unanswerable, "refusal"),
    Case("What is the average income?", unanswerable, "refusal"),
    Case("What is the average height of passengers?", unanswerable, "refusal"),
    Case("What is the median weight?", unanswerable, "refusal"),
    Case("Which cabin had the most passengers?", unanswerable, "refusal"),
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", choices=["cloud", "local"], default="cloud", help="which engine to score (default: cloud)")
    parser.add_argument("--model", help="local engine only: Ollama model name (default: NL_QUERY_MODEL)")
    args = parser.parse_args()

    if args.engine == "local":
        model_kwargs = {"model": args.model} if args.model else {}
        warmup_model(**model_kwargs)
        llm = build_chat_model("local", **model_kwargs)
        label = args.model or NL_QUERY_MODEL
    else:
        llm = build_chat_model("cloud")
        label = CLOUD_MODEL
    df = dataset()

    print(f"Engine: {args.engine} ({label})\n")
    results: list[tuple[Case, bool, float]] = []
    for case in CASES:
        started = time.perf_counter()
        try:
            answer = answer_question(df, case.question, llm=llm)
            passed = case.check(answer)
            shown = answer.table["rows"] if answer.table else answer.answer
        except Exception as exc:  # noqa: BLE001 — an error is a failed case
            passed, shown = False, f"ERROR {exc}"
        seconds = time.perf_counter() - started
        results.append((case, passed, seconds))
        mark = "PASS" if passed else "FAIL"
        print(f"{mark}  {seconds:5.1f}s  [{case.category}] {case.question}\n      -> {str(shown)[:120]}")

    passed_total = sum(p for _, p, _ in results)
    print(f"\nAccuracy: {passed_total}/{len(results)} ({passed_total / len(results):.0%})")
    for category in dict.fromkeys(c.category for c in CASES):
        group = [p for c, p, _ in results if c.category == category]
        print(f"  {category:<12} {sum(group)}/{len(group)}")
    times = [s for _, _, s in results]
    print(f"Latency: median {statistics.median(times):.1f}s, max {max(times):.1f}s")


if __name__ == "__main__":
    main()
