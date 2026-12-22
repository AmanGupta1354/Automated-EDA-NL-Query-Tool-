"""
routers/query.py — POST /query/{dataset_id}: the chat.

The chat answers questions about the uploaded dataset and about machine
learning / statistics, and politely declines anything else. See
core/chat_router.py for how a question is routed:

  model_advice / encoding_advice  -> ML Guide (cached per target)
  cleaning_advice                 -> clean advisor
  concept                         -> built-in ML notes, or the local model as a tutor
  data                            -> NL-Query engine (pandas code, run safely)
  off_topic                       -> refusal with examples of what to ask

A plain `def` (not `async def`) on purpose: LLM calls block for seconds,
and FastAPI runs sync routes in a worker thread, so other requests keep
being served meanwhile.
"""

from __future__ import annotations

import re
import time
from dataclasses import asdict

from fastapi import APIRouter

from app.core.chat_router import (
    CONCEPT_PHRASE,
    OFF_TOPIC_REPLY,
    cleaning_answer,
    encoding_answer,
    predicted_column,
    route_by_rules,
    route_question,
)
from app.core.fast_answers import try_fast_answer
from app.core.clean_advisor import suggest_cleaning
from app.core.guide_explainer import baseline_table, summarize_guide, target_from_question
from app.core.llm import build_chat_model
from app.core.ml_knowledge import answer_concept
from app.core.nl_query_agent import answer_question
from app.models import QueryRequest, QueryResponse
from app.session_store import session_store

router = APIRouter(tags=["query"])

MAX_CACHED_ANSWERS = 200


def cache_key(question: str) -> str:
    """'What is the mean of Age?' and 'what is the mean of age' are one question."""
    return " ".join(re.sub(r"[^\w\s]", " ", question.lower()).split())


def _fast_path_applies(question: str, columns: list[str]) -> bool:
    """Try the instant rules for data questions, and for questions the rules
    router can't place; not for "what is X" concept questions."""
    decision = route_by_rules(question, columns)
    if decision is None or decision.route == "data":
        return True
    return decision.route == "concept" and not CONCEPT_PHRASE.search(question)


@router.post("/query/{dataset_id}", response_model=QueryResponse)
def query_dataset(dataset_id: str, body: QueryRequest) -> QueryResponse:
    session = session_store.get_ready_session(dataset_id)
    started = time.perf_counter()
    key = cache_key(body.question)
    cached = session.answer_cache.get(key)
    if cached is not None:
        return QueryResponse(**{**cached, "question": body.question, "engine": "cache",
                                "duration_ms": int((time.perf_counter() - started) * 1000)})

    response = _answer(session, dataset_id, body.question, started, body.engine)
    if len(session.answer_cache) >= MAX_CACHED_ANSWERS:
        session.answer_cache.pop(next(iter(session.answer_cache)))
    session.answer_cache[key] = response.model_dump()
    return response


def _answer(session, dataset_id: str, question: str, started: float, engine: str) -> QueryResponse:
    df = session.working_df
    columns = [str(c) for c in df.columns]

    if _fast_path_applies(question, columns):
        fast = try_fast_answer(df, question)
        if fast is not None:
            return QueryResponse(dataset_id=dataset_id, question=question, route="data", **asdict(fast))

    decision = route_question(question, df, lambda: build_chat_model(engine))

    def reply(answer: str, result_type: str, source: str = "rules", **extra) -> QueryResponse:
        return QueryResponse(
            dataset_id=dataset_id, question=question, answer=answer, result_type=result_type,
            route=decision.route, attempts=0, engine=source,
            duration_ms=int((time.perf_counter() - started) * 1000), **extra,
        )

    if decision.route in ("model_advice", "encoding_advice"):
        target = (target_from_question(question, columns) if decision.route == "model_advice"
                  else predicted_column(question, columns))
        report = session_store.get_guide(dataset_id, target)
        if decision.route == "model_advice":
            return reply(
                summarize_guide(report), "guide",
                explanation=f"Cross-validated baselines for predicting '{report['target']}'.",
                table=baseline_table(report), columns_used=[report["target"]],
            )
        features = [c for c in decision.columns if c != report["target"]]
        text, table = encoding_answer(report, features)
        return reply(text, "advice", explanation="From the ML Guide's encoding & scaling plan.",
                     table=table, columns_used=features)

    if decision.route == "cleaning_advice":
        text, table = cleaning_answer(suggest_cleaning(df), decision.columns, df)
        return reply(text, "advice", explanation="Suggested by the clean advisor. Nothing has been changed yet.",
                     table=table, columns_used=decision.columns)

    if decision.route == "concept":
        if decision.topics:
            note = answer_concept(decision.topics, df)
            return reply(note["answer"], "concept", explanation=f"Built-in ML notes: {note['title']}.",
                         related=note["related"])
        return reply(decision.llm_answer or "", "concept", source=engine,
                     explanation="Answered by the model as an ML tutor (not from your data).")

    if decision.route == "off_topic":
        return reply(OFF_TOPIC_REPLY, "off_topic")

    result = answer_question(df, question, engine=engine)
    return QueryResponse(dataset_id=dataset_id, question=question, route="data", **{**asdict(result), "engine": engine})
