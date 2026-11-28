import { useCallback, useEffect, useState } from "react";
import { messageFor } from "../services/unwrap.js";

// Load a stable callback's data. Only the current loader and retry may supply
// visible data, including the render before React cleans up a superseded effect.
export function useApiData(load, { initial = null, errorMessage = "Failed to load data." } = {}) {
  const [result, setResult] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const current = result?.load === load && result.attempt === attempt ? result : null;

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    void Promise.resolve().then(async () => {
      if (signal.aborted) return;
      try {
        const data = await load(signal);
        if (!signal.aborted) setResult({ load, attempt, data, error: "" });
      } catch (error) {
        if (!signal.aborted) setResult({ load, attempt, error: messageFor(error, errorMessage) });
      }
    });
    return () => controller.abort();
  }, [load, attempt, errorMessage]);

  const reload = useCallback(() => setAttempt(value => value + 1), []);
  const setData = useCallback((value) => {
    setResult(previous => {
      if (previous?.load !== load || previous.attempt !== attempt || previous.error) return previous;
      const data = typeof value === "function" ? value(previous.data) : value;
      return { ...previous, data };
    });
  }, [load, attempt]);

  return { data: current && !current.error ? current.data : initial, isLoading: !current,
    error: current?.error || "", reload, setData };
}
