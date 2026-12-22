"""
routers/llm.py — GET /llm/status, POST /llm/warmup

Lets the UI show whether the local model is ready and load it before
the first NL-Query question. Sync routes, so a slow warm-up runs in a
worker thread and does not block other requests.
"""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter

from app.core.llm import get_status, warmup_model
from app.models import LLMStatusResponse

router = APIRouter(prefix="/llm", tags=["llm"])


@router.get("/status", response_model=LLMStatusResponse)
def llm_status() -> LLMStatusResponse:
    return LLMStatusResponse(**asdict(get_status()))


@router.post("/warmup", response_model=LLMStatusResponse)
def llm_warmup() -> LLMStatusResponse:
    return LLMStatusResponse(**asdict(warmup_model()))
