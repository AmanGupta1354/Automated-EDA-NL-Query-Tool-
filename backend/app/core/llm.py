"""
llm.py — The two language-model engines: client construction, status, warm-up.

  cloud  (default)  a hosted model over an API: answers in about a second,
                    needs an API key and an internet connection.
  local  (fallback) a model served by Ollama on this computer: private and
                    offline, but slow on a CPU. It is only loaded when the
                    user agrees to switch to it, never on its own.

A cloud failure (no key, bad key, rate limit, network) raises
CloudLLMError so the UI can offer the local engine instead. Local
problems raise LLMUnavailableError.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import httpx
from langchain_ollama import ChatOllama

from app.config import (
    CLOUD_API_KEY,
    CLOUD_MAX_TOKENS,
    CLOUD_MODEL,
    CLOUD_REASONING_EFFORT,
    CLOUD_TIMEOUT_SECONDS,
    NL_QUERY_MODEL,
    OLLAMA_BASE_URL,
    OLLAMA_KEEP_ALIVE,
    OLLAMA_NUM_CTX,
    OLLAMA_NUM_PREDICT,
)

Engine = Literal["cloud", "local"]

STATUS_TIMEOUT_SECONDS = 5
WARMUP_TIMEOUT_SECONDS = 300


class LLMUnavailableError(Exception):
    """The local engine is not running or its model is not installed.
    Maps to a 503 llm_unavailable response."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class CloudLLMError(Exception):
    """The cloud engine could not answer. Maps to a 503 cloud_failed
    response, which the UI turns into an offer to use the local engine."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


@dataclass
class LLMStatus:
    cloud_configured: bool
    ollama_running: bool
    model_installed: bool
    model_loaded: bool


def _matches(name: str, model: str) -> bool:
    """'llama3.1' matches 'llama3.1:latest'; an explicit tag must match exactly."""
    if ":" in model:
        return name == model
    return name.split(":", 1)[0] == model


def _cloud_reason(exc: Exception) -> str:
    """A short, plain reason for a cloud failure, without provider details."""
    text = f"{type(exc).__name__} {exc}".lower()
    if "401" in text or "auth" in text or "invalid api key" in text:
        return "The cloud API key was rejected."
    if "429" in text or "rate" in text:
        return "The cloud model's free limit was reached for now."
    if "timeout" in text or "timed out" in text:
        return "The cloud model took too long to reply."
    if "connect" in text or "network" in text or "resolve" in text:
        return "The cloud model could not be reached. Check the internet connection."
    return "The cloud model returned an error."


class _CloudChat:
    """The hosted chat model, with every failure turned into CloudLLMError.
    Same .invoke() / .stream() surface the engines already use."""

    def __init__(self, client):
        self._client = client

    def invoke(self, messages):
        try:
            return self._client.invoke(messages)
        except Exception as exc:  # noqa: BLE001 — every cloud failure is offered a local fallback
            raise CloudLLMError(_cloud_reason(exc)) from exc

    def stream(self, messages):
        try:
            yield from self._client.stream(messages)
        except Exception as exc:  # noqa: BLE001
            raise CloudLLMError(_cloud_reason(exc)) from exc


def _cloud_model(temperature: float, json_mode: bool) -> _CloudChat:
    if not CLOUD_API_KEY:
        raise CloudLLMError("No cloud API key is set in backend/.env.")
    from langchain_groq import ChatGroq  # imported lazily: only the cloud engine needs it

    kwargs = {"model_kwargs": {"response_format": {"type": "json_object"}}} if json_mode else {}
    if CLOUD_REASONING_EFFORT:
        kwargs["reasoning_effort"] = CLOUD_REASONING_EFFORT
    return _CloudChat(
        ChatGroq(
            model=CLOUD_MODEL,
            groq_api_key=CLOUD_API_KEY,
            temperature=temperature,
            max_tokens=CLOUD_MAX_TOKENS,
            request_timeout=CLOUD_TIMEOUT_SECONDS,
            max_retries=1,
            **kwargs,
        )
    )


def build_chat_model(
    engine: Engine = "cloud",
    temperature: float = 0.0,
    json_mode: bool = True,
    model: str | None = None,
):
    if engine == "cloud":
        return _cloud_model(temperature, json_mode)
    kwargs = {"format": "json", "num_predict": OLLAMA_NUM_PREDICT} if json_mode else {}
    return ChatOllama(
        model=model or NL_QUERY_MODEL,
        base_url=OLLAMA_BASE_URL,
        temperature=temperature,
        num_ctx=OLLAMA_NUM_CTX,
        keep_alive=OLLAMA_KEEP_ALIVE,
        **kwargs,
    )


def get_status(model: str = NL_QUERY_MODEL) -> LLMStatus:
    """Cloud: is a key configured. Local: is Ollama up, the model installed
    and already in memory. Only reads; never loads anything."""
    cloud = bool(CLOUD_API_KEY)
    try:
        with httpx.Client(base_url=OLLAMA_BASE_URL, timeout=STATUS_TIMEOUT_SECONDS) as client:
            tags = client.get("/api/tags").json().get("models", [])
            running = client.get("/api/ps").json().get("models", [])
    except httpx.HTTPError:
        return LLMStatus(cloud, False, False, False)

    return LLMStatus(
        cloud_configured=cloud,
        ollama_running=True,
        model_installed=any(_matches(m.get("name", ""), model) for m in tags),
        model_loaded=any(_matches(m.get("name", ""), model) for m in running),
    )


def warmup_model(model: str = NL_QUERY_MODEL) -> LLMStatus:
    """Load the local model into memory. Blocks until it is loaded. Called
    only after the user agrees to switch to the local engine."""
    status = get_status(model)
    if not status.ollama_running:
        raise LLMUnavailableError(
            "The local model runs through the Ollama app, which is not running. Start Ollama and try again."
        )
    if not status.model_installed:
        raise LLMUnavailableError(
            "The local model is not installed yet. See the README for the one-line install."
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
        raise LLMUnavailableError(f"Could not load the local model: {exc}") from exc

    return get_status(model)
