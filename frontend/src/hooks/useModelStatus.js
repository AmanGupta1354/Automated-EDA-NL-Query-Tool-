/**
 * hooks/useModelStatus.js — Status of the local Ollama model, and a
 * warm-up action that loads it before the first NL-Query question.
 *
 * Polls the backend so the UI notices when Ollama unloads the model
 * after its keep-alive window, or when the Ollama app is started.
 */

import { useCallback, useEffect, useState } from "react";
import { getLlmStatus, warmupLlm } from "../api/client";

const POLL_INTERVAL_MS = 30_000;

export function useModelStatus() {
  const [status, setStatus] = useState(null);
  const [backendDown, setBackendDown] = useState(false);
  const [warming, setWarming] = useState(false);
  const [warmupError, setWarmupError] = useState(null);

  const refresh = useCallback(async () => {
    try {
      setStatus(await getLlmStatus());
      setBackendDown(false);
    } catch {
      setBackendDown(true);
    }
  }, []);

  useEffect(() => {
    // Initial fetch, deferred so no state is set synchronously in the effect.
    const initial = setTimeout(refresh, 0);
    const timer = setInterval(refresh, POLL_INTERVAL_MS);
    return () => {
      clearTimeout(initial);
      clearInterval(timer);
    };
  }, [refresh]);

  const warmup = useCallback(async () => {
    setWarming(true);
    setWarmupError(null);
    try {
      setStatus(await warmupLlm());
    } catch (err) {
      setWarmupError(err.message);
      refresh();
    } finally {
      setWarming(false);
    }
  }, [refresh]);

  return { status, backendDown, warming, warmupError, warmup, refresh };
}
