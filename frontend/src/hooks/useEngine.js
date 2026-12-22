/**
 * hooks/useEngine.js — Which model answers, and the switch to the local one.
 *
 * Every model request goes through run(task). task(engine) is called with
 * "cloud" first. If the cloud fails (error code cloud_failed), nothing is
 * loaded on its own: Pixel asks whether to switch to the local model.
 *   yes -> the local model is loaded (a side loader shows meanwhile), Pixel
 *          says it is done, and the same task re-runs on "local".
 *   no  -> the original error is passed on to the caller.
 * Once switched, later requests stay local until the user picks the cloud
 * again.
 */

import { useCallback, useRef, useState } from "react";
import { warmupLlm } from "../api/client";

const DONE_VISIBLE_MS = 3200;

export function useEngine({ onStatus } = {}) {
  const [engine, setEngine] = useState("cloud");
  // null | { phase: "ask" | "loading" | "done" | "error", reason?, message? }
  const [prompt, setPrompt] = useState(null);
  const pending = useRef(null);
  const doneTimer = useRef(null);

  const dismiss = useCallback(() => {
    clearTimeout(doneTimer.current);
    setPrompt(null);
  }, []);

  const switchToLocal = useCallback(async () => {
    setPrompt((p) => ({ ...p, phase: "loading" }));
    try {
      onStatus?.(await warmupLlm());
      setEngine("local");
      setPrompt({ phase: "done" });
      clearTimeout(doneTimer.current);
      doneTimer.current = setTimeout(() => setPrompt(null), DONE_VISIBLE_MS);
      return true;
    } catch (err) {
      setPrompt({ phase: "error", message: err.message });
      return false;
    }
  }, [onStatus]);

  const answer = useCallback(
    async (yes) => {
      const waiting = pending.current;
      pending.current = null;
      if (!waiting) return;
      if (!yes) {
        setPrompt(null);
        waiting.reject(waiting.error);
        return;
      }
      if (await switchToLocal()) {
        try {
          waiting.resolve(await waiting.task("local"));
        } catch (err) {
          waiting.reject(err);
        }
      } else {
        waiting.reject(waiting.error);
      }
    },
    [switchToLocal]
  );

  const run = useCallback(
    async (task) => {
      try {
        return await task(engine);
      } catch (error) {
        if (engine !== "cloud" || error.code !== "cloud_failed") throw error;
        // A second failure while Pixel is already asking just waits for
        // the same answer.
        if (pending.current) pending.current.reject(pending.current.error);
        setPrompt({ phase: "ask", reason: error.message });
        return new Promise((resolve, reject) => {
          pending.current = { task, error, resolve, reject };
        });
      }
    },
    [engine]
  );

  const backToCloud = useCallback(() => {
    setEngine("cloud");
    dismiss();
  }, [dismiss]);

  return { engine, prompt, run, answer, dismiss, backToCloud };
}
