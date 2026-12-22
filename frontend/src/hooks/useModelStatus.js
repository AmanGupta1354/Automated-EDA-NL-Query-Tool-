/**
 * hooks/useModelStatus.js — Whether the backend is up, whether a cloud key
 * is configured, and whether the local fallback model is loaded.
 *
 * Read-only: this never loads the local model. That happens only through
 * useEngine, after the user agrees to switch.
 */

import { useCallback, useEffect, useState } from "react";
import { getLlmStatus } from "../api/client";

const POLL_INTERVAL_MS = 30_000;

export function useModelStatus() {
  const [status, setStatus] = useState(null);
  const [backendDown, setBackendDown] = useState(false);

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

  return { status, backendDown, refresh, setStatus };
}
