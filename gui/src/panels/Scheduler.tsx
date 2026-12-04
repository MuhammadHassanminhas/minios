import { useState, type FormEvent } from "react";
import { api, ApiError, type ScheduleResult } from "@/lib/api";
import { GanttView } from "@/components/gantt/gantt-view";

const ALGORITHMS = ["fcfs", "sjf", "srtf", "rr", "priority", "mlfq"];
const COLUMNS = ["CT", "TAT", "WT", "RT"] as const;
const FIELD = "rounded border border-line bg-page px-2 py-1 font-mono text-sm";

function Metrics({ result }: { result: ScheduleResult }) {
  const summary = result.text.split("\n").at(-1);

  return (
    <div className="overflow-x-auto">
      <table className="font-mono text-sm">
        <thead>
          <tr>
            {["PID", ...COLUMNS].map((column) => (
              <th key={column} scope="col" className="border border-line px-3 py-1 text-left">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {result.rows.map((row) => (
            <tr key={row.pid}>
              <td data-metric={`${row.pid}-PID`} className="border border-line px-3 py-1">
                {row.name}
              </td>
              {COLUMNS.map((column) => (
                <td key={column} data-metric={`${row.pid}-${column}`} className="border border-line px-3 py-1">
                  {row[column.toLowerCase() as Lowercase<typeof column>]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p data-metric="summary" className="mt-2 font-mono text-sm">
        {summary}
      </p>
    </div>
  );
}

export default function Scheduler() {
  const [algo, setAlgo] = useState("fcfs");
  const [quantum, setQuantum] = useState("4");
  const [preempt, setPreempt] = useState(false);
  const [aging, setAging] = useState(false);
  const [result, setResult] = useState<ScheduleResult | null>(null);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setProblem("");
    setResult(null);
    try {
      setResult(
        await api.sched({
          algo,
          quantum: algo === "rr" && quantum.trim() ? quantum.trim() : null,
          preempt: algo === "priority" && preempt,
          aging: algo === "priority" && aging,
        }),
      );
    } catch (error) {
      setProblem(error instanceof ApiError ? `ERR ${error.code}: ${error.message}` : "not connected");
    }
    setBusy(false);
  }

  return (
    <div className="mt-4 flex flex-col gap-4">
      <form onSubmit={run} className="flex flex-wrap items-center gap-4 text-sm">
        <label className="flex items-center gap-2">
          Algorithm
          <select name="algo" value={algo} onChange={(event) => setAlgo(event.target.value)} className={FIELD}>
            {ALGORITHMS.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </label>
        {algo === "rr" && (
          <label className="flex items-center gap-2">
            Quantum
            <input
              name="quantum"
              inputMode="numeric"
              value={quantum}
              onChange={(event) => setQuantum(event.target.value)}
              className={`w-20 ${FIELD}`}
            />
          </label>
        )}
        {algo === "priority" && (
          <>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                name="preempt"
                checked={preempt}
                onChange={(event) => setPreempt(event.target.checked)}
              />
              --preempt
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" name="aging" checked={aging} onChange={(event) => setAging(event.target.checked)} />
              --aging
            </label>
          </>
        )}
        <button type="submit" disabled={busy} className="rounded border border-line px-3 py-1">
          Run
        </button>
      </form>
      {problem && (
        <p role="alert" className="font-mono text-sm text-bad">
          {problem}
        </p>
      )}
      {result && (
        <>
          <GanttView
            key={result.text}
            runs={[{ id: "run", label: result.quantum === null ? result.algo : `${result.algo} ${result.quantum}`, segments: result.gantt }]}
            mark
          />
          <Metrics result={result} />
        </>
      )}
      {!result && !problem && <p className="text-sm text-muted-foreground">Runs on the processes loaded in the shell.</p>}
    </div>
  );
}
