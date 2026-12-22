"""
config.py — App-wide settings read from environment variables.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()

FRONTEND_ORIGINS = os.environ.get(
    "FRONTEND_ORIGINS", "http://localhost:5173,http://localhost:3000"
).split(",")
LOCAL_ORIGIN_REGEX = r"http://(localhost|127\.0\.0\.1):\d+"

# NL-Query runs on a local Ollama server: no API key, and the data never
# leaves this machine. Pull the model first with `ollama pull llama3.1`.
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
NL_QUERY_MODEL = os.environ.get("NL_QUERY_MODEL", "llama3.1")

# How long Ollama keeps the model in memory after the last request.
OLLAMA_KEEP_ALIVE = os.environ.get("OLLAMA_KEEP_ALIVE", "30m")

# Context window for every call. Warm-up and queries MUST use the same
# value: Ollama reloads the model when num_ctx changes, which would undo
# the warm-up.
OLLAMA_NUM_CTX = int(os.environ.get("OLLAMA_NUM_CTX", "8192"))

# Upper bound on tokens the model may write for one JSON reply (a pandas
# plan or a routing decision). On a CPU every token costs ~0.2 s, so a
# model that rambles is cut off instead of stalling the chat.
OLLAMA_NUM_PREDICT = int(os.environ.get("OLLAMA_NUM_PREDICT", "320"))

# ---- cloud engine (default) -------------------------------------------------
# A hosted model over Groq's API. The key is read from backend/.env, where it
# may be named GROQ_API_KEY or grok_api_key (Windows environment names are
# case-insensitive; dotenv on other systems is not, so both are checked).
CLOUD_API_KEY = (
    os.environ.get("GROQ_API_KEY")
    or os.environ.get("grok_api_key")
    or os.environ.get("GROK_API_KEY")
    or ""
).strip().strip('"').strip("'")
CLOUD_MODEL = os.environ.get("CLOUD_MODEL", "openai/gpt-oss-120b")
# Reasoning models think before answering; "low" keeps replies fast. Empty
# for models without a reasoning setting.
CLOUD_REASONING_EFFORT = os.environ.get("CLOUD_REASONING_EFFORT", "low")
CLOUD_MAX_TOKENS = int(os.environ.get("CLOUD_MAX_TOKENS", "1200"))
CLOUD_TIMEOUT_SECONDS = float(os.environ.get("CLOUD_TIMEOUT_SECONDS", "30"))
