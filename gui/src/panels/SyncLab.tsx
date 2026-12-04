import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, ApiError, type SyncEvent, type SyncSummary } from "@/lib/api";

const PROBLEMS = ["race", "bounded-buffer", "philosophers", "readers-writers"];
const FIELD = "rounded border border-line bg-page px-2 py-1 font-mono text-sm";

function Count({ name, value, change }: { name: string; value: string; change: (value: string) => void }) {
  return (
    <label className="flex items-center gap-2">
      {name}
      <input
        name={name}
        inputMode="numeric"
        placeholder="default"
        value={value}
        onChange={(event) => change(event.target.value)}
        className={`w-24 ${FIELD}`}
      />
    </label>
  );
}

export default function SyncLab({ active }: { active: boolean }) {
  const [problem, setProblem] = useState("race");
  const [threads, setThreads] = useState("");
  const [seconds, setSeconds] = useState("");
  const [deadlock, setDeadlock] = useState(false);
  const [events, setEvents] = useState<SyncEvent[]>([]);
  const [summary, setSummary] = useState("");
  const [failure, setFailure] = useState("");
  const [running, setRunning] = useState(false);
  const source = useRef<EventSource | null>(null);
  const attempt = useRef(0);
  const end = useRef<HTMLLIElement>(null);

  function stop() {
    attempt.current += 1;
    source.current?.close();
    source.current = null;
    setRunning(false);
  }

  useEffect(() => {
    if (!active) {
      stop();
    }
  }, [active]);

  useEffect(() => () => source.current?.close(), []);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [events]);

  function watch(runId: string) {
    const stream = api.syncStream(runId);
    source.current = stream;
    stream.addEventListener("log", (message) => {
      const event: SyncEvent = JSON.parse(message.data);
      setEvents((old) => [...old, event]);
    });
    stream.addEventListener("done", (message) => {
      const done: SyncSummary = JSON.parse(message.data);
      setSummary(done.text);
      stop();
    });
    stream.onerror = () => {
      setFailure("not connected");
      stop();
    };
  }

  async function start(event: FormEvent) {
    event.preventDefault();
    stop();
    const mine = attempt.current;
    setEvents([]);
    setSummary("");
    setFailure("");
    setRunning(true);
    const timed = problem !== "race";
    try {
      const { run_id } = await api.syncStart(problem, {
        threads: timed && threads.trim() ? threads.trim() : null,
        seconds: timed && seconds.trim() ? seconds.trim() : null,
        deadlock: problem === "philosophers" && deadlock,
      });
      if (mine === attempt.current) {
        watch(run_id);
      }
    } catch (error) {
      setFailure(error instanceof ApiError ? `ERR ${error.code}: ${error.message}` : "not connected");
      setRunning(false);
    }
  }

  return (
    <div className="mt-4 flex flex-col gap-4">
      <form onSubmit={start} className="flex flex-wrap items-center gap-4 text-sm">
        <label className="flex items-center gap-2">
          Problem
          <select name="problem" value={problem} onChange={(event) => setProblem(event.target.value)} className={FIELD}>
            {PROBLEMS.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
        {problem !== "race" && (
          <>
            <Count name="threads" value={threads} change={setThreads} />
            <Count name="seconds" value={seconds} change={setSeconds} />
          </>
        )}
        {problem === "philosophers" && (
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              name="deadlock"
              checked={deadlock}
              onChange={(event) => setDeadlock(event.target.checked)}
            />
            --deadlock
          </label>
        )}
        <button type="submit" disabled={running} className="rounded border border-line px-3 py-1 disabled:text-muted-foreground">
          Start
        </button>
        {running && <span className="text-muted-foreground">running</span>}
      </form>
      {failure && (
        <p role="alert" className="font-mono text-sm text-bad">
          {failure}
        </p>
      )}
      {summary && (
        <pre
          data-summary={summary}
          className={`overflow-x-auto rounded border border-line bg-subtle p-3 font-mono text-sm ${
            summary.startsWith("ERR ") ? "text-bad" : ""
          }`}
        >
          {summary}
        </pre>
      )}
      {events.length > 0 && (
        <ol aria-label="Sync log" className="max-h-[50vh] overflow-auto rounded border border-line p-3 font-mono text-sm">
          {events.map((entry, index) => (
            <li key={index} data-event={entry.kind} className="whitespace-pre">
              {entry.line}
            </li>
          ))}
          <li ref={end} aria-hidden="true" />
        </ol>
      )}
    </div>
  );
}
