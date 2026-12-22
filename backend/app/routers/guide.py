"""
routers/guide.py — POST /guide/{dataset_id}, POST /guide/{dataset_id}/explain

The ML Guide: problem type, data issues, preprocessing plan, models to
try, cross-validated baselines and starter code for a chosen target.
Sync routes, because baselines and the LLM explanation take seconds.
"""

from __future__ import annotations

import itertools

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.core.guide_explainer import stream_explanation
from app.core.llm import LLMUnavailableError, get_status
from app.models import GuideRequest
from app.session_store import session_store

router = APIRouter(prefix="/guide", tags=["guide"])


@router.post("/{dataset_id}")
def get_guide(dataset_id: str, body: GuideRequest) -> dict:
    report = session_store.get_guide(dataset_id, body.target)
    return {"dataset_id": dataset_id, **report}


@router.post("/{dataset_id}/explain")
def explain_guide(dataset_id: str, body: GuideRequest) -> StreamingResponse:
    """Plain-English explanation, streamed as text while the model writes it."""
    report = session_store.get_guide(dataset_id, body.target)

    # Check before streaming starts: once the 200 is sent, an error can
    # no longer become a proper {error, message} response.
    if body.engine == "local":
        status = get_status()
        if not status.ollama_running:
            raise LLMUnavailableError("The local model runs through the Ollama app, which is not running.")
        if not status.model_installed:
            raise LLMUnavailableError("The local model is not installed yet. See the README for the one-line install.")
        chunks = stream_explanation(report, engine="local")
    else:
        # Pull the first piece before answering, so a cloud failure (bad key,
        # rate limit) still becomes a cloud_failed error the UI can act on.
        chunks = stream_explanation(report, engine="cloud")
        first = next(chunks, "")
        chunks = itertools.chain([first], chunks)

    return StreamingResponse(chunks, media_type="text/plain; charset=utf-8")
