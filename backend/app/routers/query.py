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

import time
from dataclasses import asdict

from fastapi import APIRouter

from app.core.chat_router import (
    OFF_TOPIC_REPLY,
    cleaning_answer,
    encoding_answer,
    predicted_column,
    route_question,
)
from app.core.clean_advisor import suggest_cleaning
from app.core.guide_explainer import baseline_table, summarize_guide, target_from_question
from app.core.llm import build_chat_model
from app.core.ml_knowledge import answer_concept
from app.core.nl_query_agent import answer_question
from app.models import QueryRequest, QueryResponse
from app.session_store import session_store

router = APIRouter(tags=["query"])


@router.post("/query/{dataset_id}", response_model=QueryResponse)
def query_dataset(dataset_id: str, body: QueryRequest) -> QueryResponse:
    session = session_store.get_ready_session(dataset_id)
    df = session.working_df
    question = body.question
    started = time.perf_counter()
    decision = route_question(question, df, build_chat_model)

    def reply(answer: str, result_type: str, **extra) -> QueryResponse:
        return QueryResponse(
            dataset_id=dataset_id, question=question, answer=answer, result_type=result_type,
            route=decision.route, attempts=0,
            duration_ms=int((time.perf_counter() - started) * 1000), **extra,
        )

    if decision.route in ("model_advice", "encoding_advice"):
        columns = [str(c) for c in df.columns]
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
        return reply(decision.llm_answer or "", "concept",
                     explanation="Answered by the local model as an ML tutor (not from your data).")

    if decision.route == "off_topic":
        return reply(OFF_TOPIC_REPLY, "off_topic")

    result = answer_question(df, question)
    return QueryResponse(dataset_id=dataset_id, question=question, route="data", **asdict(result))
