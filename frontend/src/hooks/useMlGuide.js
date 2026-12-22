/**
 * hooks/useMlGuide.js — Loads the ML Guide report for a target column,
 * and the optional plain-English explanation from the model.
 *
 * The report is re-fetched whenever `dataVersion` changes (after a
 * cleaning step or a reset), because the backend clears its cached
 * report when the working data changes.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { explainGuide, getGuide } from "../api/client";

export function useMlGuide(datasetId, dataVersion, runModel = (task) => task("cloud")) {
  const [target, setTarget] = useState(null);
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [explanation, setExplanation] = useState(null);
  const [explaining, setExplaining] = useState(false);
  const requestId = useRef(0);
  // Last analyzed target, read by the reload effect below without making
  // target a dependency (picking a target already loads it directly).
  const targetRef = useRef(null);

  const load = useCallback(
    async (nextTarget) => {
      if (!datasetId) {
        targetRef.current = null;
        return;
      }
      const id = ++requestId.current;
      setLoading(true);
      setError(null);
      setExplanation(null);
      try {
        const body = await getGuide(datasetId, nextTarget);
        if (id !== requestId.current) return; // a newer request superseded this one
        setReport(body);
        setTarget(body.target);
        targetRef.current = body.target;
      } catch (err) {
        if (id === requestId.current) setError(err.message);
      } finally {
        if (id === requestId.current) setLoading(false);
      }
    },
    [datasetId]
  );

  // Re-analyze when the dataset or its contents change.
  useEffect(() => {
    const timer = setTimeout(() => load(targetRef.current), 0);
    return () => clearTimeout(timer);
  }, [load, dataVersion]);

  const explain = useCallback(async () => {
    if (!datasetId || !target) return;
    setExplaining(true);
    setError(null);
    setExplanation("");
    try {
      // runModel tries the cloud model first and, if it fails, lets the
      // user switch to the local one; each attempt restarts the text.
      await runModel((engine) => {
        setExplanation("");
        return explainGuide(datasetId, target, (text) => setExplanation((prev) => (prev ?? "") + text), engine);
      });
    } catch (err) {
      setExplanation(null);
      setError(err.message);
    } finally {
      setExplaining(false);
    }
  }, [datasetId, target, runModel]);

  return { target, report, loading, error, explanation, explaining, load, explain };
}
