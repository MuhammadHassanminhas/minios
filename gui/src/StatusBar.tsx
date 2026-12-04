import { useEffect, useState } from "react";
import { api, ApiError } from "./api";

const REFRESH_MS = 2000;

interface Status {
  python: string;
  processes: number;
}

export default function StatusBar() {
  const [status, setStatus] = useState<Status | null>(null);
  const [problem, setProblem] = useState("connecting");

  useEffect(() => {
    let timer = 0;
    let stopped = false;
    async function refresh() {
      try {
        const [health, table] = await Promise.all([api.health(), api.processes()]);
        setStatus({ python: health.python, processes: table.processes.length });
        setProblem("");
      } catch (error) {
        setStatus(null);
        setProblem(error instanceof ApiError ? `${error.code}: ${error.message}` : "not connected");
      }
      if (!stopped) {
        timer = window.setTimeout(refresh, REFRESH_MS);
      }
    }
    refresh();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, []);

  return (
    <footer role="status" className="flex gap-6 border-t border-line bg-subtle px-4 py-2 text-sm">
      {status ? (
        <>
          <span className="text-good">connected · python {status.python}</span>
          <span className="text-muted">processes: {status.processes}</span>
        </>
      ) : (
        <span className={problem === "connecting" ? "text-muted" : "text-bad"}>{problem}</span>
      )}
    </footer>
  );
}
