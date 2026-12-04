import { useState, type FormEvent } from "react";
import { api, ApiError, type Advice, type AdviceRow, type Pcb } from "@/lib/api";

const NAMES: Record<string, string> = { fcfs: "FCFS", sjf: "SJF", srtf: "SRTF", priority: "Priority", rr: "RR" };
const COLUMNS = ["AVG_WT", "AVG_TAT", "AVG_RT", "SWITCHES", "MAX_WT"];
const FIELD = "rounded border border-line bg-page px-2 py-1 font-mono text-sm";
const CELL = "border border-line px-3 py-1";

function two(value: number) {
  if (Number.isInteger(value * 8) && !Number.isInteger(value * 4)) {
    const low = Math.floor(value * 100);
    return ((low % 2 === 0 ? low : low + 1) / 100).toFixed(2);
  }
  return value.toFixed(2);
}

function quoted(text: string) {
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

function toCsv(processes: Pcb[]) {
  const rows = processes
    .filter((p) => p.state !== "TERMINATED")
    .map((p) => [p.pid, quoted(p.name), p.arrival, p.burst, p.priority].join(","));
  return ["pid,name,arrival,burst,priority", ...rows].join("\n") + "\n";
}

function values(row: AdviceRow) {
  return [two(row.avg_wt), two(row.avg_tat), two(row.avg_rt), String(row.switches), String(row.max_wt)];
}

function Ranking({ rows }: { rows: AdviceRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="font-mono text-sm">
        <thead>
          <tr>
            {["ALGO", "QUANTUM", ...COLUMNS, "DROPPED"].map((column) => (
              <th key={column} scope="col" className={`${CELL} text-left`}>
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={`${row.algo}-${row.quantum}`}
              data-adv={`${row.algo}-${row.quantum ?? "-"}`}
              className={row.dropped ? "bg-subtle text-muted-foreground" : undefined}
            >
              <td data-metric="ALGO" className={CELL}>
                {NAMES[row.algo]}
              </td>
              <td data-metric="QUANTUM" className={CELL}>
                {row.quantum ?? "-"}
              </td>
              {values(row).map((value, index) => (
                <td key={COLUMNS[index]} data-metric={COLUMNS[index]} className={CELL}>
                  {value}
                </td>
              ))}
              <td data-metric="DROPPED" className={CELL}>
                {row.dropped ?? "-"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Report({ advice }: { advice: Advice }) {
  const lines = advice.text.split("\n");
  const line = (prefix: string) => lines.find((text) => text.startsWith(prefix));

  return (
    <div className="flex flex-col gap-3 font-mono text-sm">
      <p data-line="profile">{line("PROFILE:")}</p>
      <p data-line="rank">{line("RANK BY ")}</p>
      <Ranking rows={advice.rows} />
      <p data-line="recommend" className="font-semibold">
        {line("RECOMMEND:")}
      </p>
      <p data-line="runner-up">{line("RUNNER_UP:")}</p>
      <p data-line="trade-off">TRADE_OFF: {advice.trade_off}</p>
      {advice.starvation.map((warning) => (
        <p key={warning} data-line="starvation" className="text-bad">
          {warning}
        </p>
      ))}
    </div>
  );
}

export default function Advisor() {
  const [source, setSource] = useState("file");
  const [path, setPath] = useState("workloads/sample.csv");
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setProblem("");
    setAdvice(null);
    try {
      const body = source === "file" ? { path } : { csv: toCsv((await api.processes()).processes) };
      setAdvice(await api.advise(body));
    } catch (error) {
      setProblem(error instanceof ApiError ? `ERR ${error.code}: ${error.message}` : "not connected");
    }
    setBusy(false);
  }

  return (
    <div className="mt-4 flex flex-col gap-4">
      <form onSubmit={run} className="flex flex-wrap items-center gap-4 text-sm">
        <label className="flex items-center gap-2">
          Source
          <select name="source" value={source} onChange={(event) => setSource(event.target.value)} className={FIELD}>
            <option value="file">workload file</option>
            <option value="current">current processes</option>
          </select>
        </label>
        {source === "file" && (
          <label className="flex items-center gap-2">
            Path
            <input
              name="path"
              list="workload-files"
              value={path}
              onChange={(event) => setPath(event.target.value)}
              spellCheck={false}
              className={`w-72 ${FIELD}`}
            />
            <datalist id="workload-files">
              <option value="workloads/sample.csv" />
              <option value="workloads/starve.csv" />
            </datalist>
          </label>
        )}
        <button type="submit" disabled={busy} className="rounded border border-line px-3 py-1">
          Advise
        </button>
      </form>
      {problem && (
        <p role="alert" className="font-mono text-sm text-bad">
          {problem}
        </p>
      )}
      {advice && <Report advice={advice} />}
      {!advice && !problem && <p className="text-sm text-muted-foreground">Compares the scheduling algorithms on one workload.</p>}
    </div>
  );
}
