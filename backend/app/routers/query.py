"""
routers/query.py — POST /query/{dataset_id}

Runs the NL-Query engine against the session's CURRENT working_df.
Modelling questions ("which model should I use to predict X?") are not
pandas computations, so they are answered from the ML Guide instead.

A plain `def` (not `async def`) on purpose: the LLM call blocks for
seconds, and FastAPI runs sync routes in a worker thread, so other
requests (EDA, model status) keep being served meanwhile.
"""

from __future__ import annotations

import time
from dataclasses import asdict

from fastapi import APIRouter

from app.core.guide_explainer import (
    baseline_table,
    is_modelling_question,
    summarize_guide,
    target_from_question,
)
from app.core.nl_query_agent import answer_question
from app.models import QueryRequest, QueryResponse
from app.session_store import session_store

router = APIRouter(tags=["query"])


@router.post("/query/{dataset_id}", response_model=QueryResponse)
def query_dataset(dataset_id: str, body: QueryRequest) -> QueryResponse:
    session = session_store.get_ready_session(dataset_id)

    if is_modelling_question(body.question):
        started = time.perf_counter()
        columns = [str(c) for c in session.working_df.columns]
        target = target_from_question(body.question, columns)
        report = session_store.get_guide(dataset_id, target)
        return QueryResponse(
            dataset_id=dataset_id,
            question=body.question,
            answer=summarize_guide(report),
            result_type="guide",
            explanation=f"Cross-validated baselines for predicting '{report['target']}'.",
            table=baseline_table(report),
            columns_used=[report["target"]],
            attempts=0,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    result = answer_question(session.working_df, body.question)
    return QueryResponse(dataset_id=dataset_id, question=body.question, **asdict(result))
