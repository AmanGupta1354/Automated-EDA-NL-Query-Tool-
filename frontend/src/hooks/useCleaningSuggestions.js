/**
 * useCleaningSuggestions — the suggested cleaning method for each column
 * that has missing values or placeholder zeros. Refetched whenever the
 * data changes (each cleaning step or Start Over returns a new EDA).
 */
import { useEffect, useState } from "react";
import { getCleaningSuggestions } from "../api/client";

export function useCleaningSuggestions(datasetId, dataVersion) {
  const [suggestions, setSuggestions] = useState([]);

  useEffect(() => {
    if (!datasetId) return undefined;
    let cancelled = false;
    getCleaningSuggestions(datasetId)
      .then((body) => !cancelled && setSuggestions(body.suggestions))
      .catch(() => !cancelled && setSuggestions([]));
    return () => {
      cancelled = true;
    };
  }, [datasetId, dataVersion]);

  return { suggestions };
}
