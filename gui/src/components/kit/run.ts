import { useCallback, useState } from "react";
import { announce, errorText } from "@/lib/errors";

export function useRun() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = useCallback(async <T,>(task: () => Promise<T>): Promise<T | undefined> => {
    setBusy(true);
    setError("");
    try {
      return await task();
    } catch (problem) {
      const text = errorText(problem);
      setError(text);
      announce(text);
      return undefined;
    } finally {
      setBusy(false);
    }
  }, []);
  return { busy, error, setError, run };
}
