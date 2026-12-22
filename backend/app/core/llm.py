"""
llm.py — The local Ollama model: client construction, status, warm-up.

Loading an 8B model from disk takes 20-60 s. Without a warm-up, that
cost lands on the user's first NL-Query question. warmup_model() loads
the model ahead of time with the same num_ctx the queries use, and
keep_alive holds it in memory between questions.
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx
from langchain_ollama import ChatOllama

from app.config import (
    NL_QUERY_MODEL,
    OLLAMA_BASE_URL,
    OLLAMA_KEEP_ALIVE,
    OLLAMA_NUM_CTX,
    OLLAMA_NUM_PREDICT,
)

STATUS_TIMEOUT_SECONDS = 5
WARMUP_TIMEOUT_SECONDS = 300


class LLMUnavailableError(Exception):
    """Ollama is not reachable or the configured model is not installed.
    Maps to a 503 llm_unavailable response."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


@dataclass
class LLMStatus:
    ollama_running: bool
    model: str
    model_installed: bool
    model_loaded: bool


def _matches(name: str, model: str) -> bool:
    """'llama3.1' matches 'llama3.1:latest'; an explicit tag must match exactly."""
    if ":" in model:
        return name == model
    return name.split(":", 1)[0] == model


def build_chat_model(
    model: str = NL_QUERY_MODEL, temperature: float = 0.0, json_mode: bool = True
) -> ChatOllama:
    kwargs = {"format": "json", "num_predict": OLLAMA_NUM_PREDICT} if json_mode else {}
    return ChatOllama(
        model=model,
        base_url=OLLAMA_BASE_URL,
        temperature=temperature,
        num_ctx=OLLAMA_NUM_CTX,
        keep_alive=OLLAMA_KEEP_ALIVE,
        **kwargs,
    )


def get_status(model: str = NL_QUERY_MODEL) -> LLMStatus:
    try:
        with httpx.Client(base_url=OLLAMA_BASE_URL, timeout=STATUS_TIMEOUT_SECONDS) as client:
            tags = client.get("/api/tags").json().get("models", [])
            running = client.get("/api/ps").json().get("models", [])
    except httpx.HTTPError:
        return LLMStatus(False, model, False, False)

    return LLMStatus(
        ollama_running=True,
        model=model,
        model_installed=any(_matches(m.get("name", ""), model) for m in tags),
        model_loaded=any(_matches(m.get("name", ""), model) for m in running),
    )


def warmup_model(model: str = NL_QUERY_MODEL) -> LLMStatus:
    """Load the model into memory. Blocks until it is loaded."""
    status = get_status(model)
    if not status.ollama_running:
        raise LLMUnavailableError(
            f"Ollama is not running at {OLLAMA_BASE_URL}. Start the Ollama app and try again."
        )
    if not status.model_installed:
        raise LLMUnavailableError(
            f"Model '{model}' is not installed. Run: ollama pull {model}"
        )

    # An empty prompt makes Ollama load the model and return immediately.
    payload = {
        "model": model,
        "prompt": "",
        "keep_alive": OLLAMA_KEEP_ALIVE,
        "options": {"num_ctx": OLLAMA_NUM_CTX},
    }
    try:
        with httpx.Client(base_url=OLLAMA_BASE_URL, timeout=WARMUP_TIMEOUT_SECONDS) as client:
            response = client.post("/api/generate", json=payload)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise LLMUnavailableError(f"Could not load model '{model}': {exc}") from exc

    return get_status(model)
