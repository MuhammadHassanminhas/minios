import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";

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
    <footer
      role="status"
      className="flex h-8 shrink-0 items-center gap-4 border-t bg-sidebar px-3 font-mono text-xs tabular-nums"
    >
      {status ? (
        <>
          <span className="flex items-center gap-1.5 text-good">
            <span aria-hidden className="size-1.5 rounded-full bg-good" />
            connected · python {status.python}
          </span>
          <span className="text-muted-foreground">processes: {status.processes}</span>
        </>
      ) : (
        <span className={problem === "connecting" ? "text-muted-foreground" : "text-bad"}>{problem}</span>
      )}
    </footer>
  );
}
