import { useEffect, useState, type FormEvent } from "react";
import { api, ApiError, type Pcb, type Transition } from "@/lib/api";

const HEADS = ["PID", "NAME", "STATE", "ARR", "BURST", "REM", "PRIO", "FIRST", "FINISH"];
const SPAWN_FIELDS = ["name", "arrival", "burst", "priority"] as const;
const NO_SPAWN = { name: "", arrival: "", burst: "", priority: "" };
const TONES: Record<Pcb["state"], string> = {
  NEW: "text-muted-foreground",
  READY: "text-link",
  RUNNING: "text-good",
  WAITING: "text-ink",
  TERMINATED: "text-bad",
};
const FIELD = "rounded border border-line bg-page px-2 py-1 font-mono text-sm";
const BUTTON = "rounded border border-line px-3 py-1 text-sm";
const CELL = "border border-line px-3 py-1";

function describe(error: unknown) {
  return error instanceof ApiError ? `ERR ${error.code}: ${error.message}` : "not connected";
}

interface TableProps {
  processes: Pcb[];
  busy: boolean;
  onKill: (pid: number) => void;
}

function ProcessRows({ processes, busy, onKill }: TableProps) {
  return (
    <div className="overflow-x-auto">
      <table className="font-mono text-sm">
        <thead>
          <tr>
            {[...HEADS, "Action"].map((head) => (
              <th key={head} scope="col" className={`${CELL} text-left`}>
                {head}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {processes.map((proc) => (
            <tr key={proc.pid} data-pid={proc.pid}>
              <td className={CELL}>{proc.pid}</td>
              <td className={CELL}>{proc.name}</td>
              <td className={`${CELL} ${TONES[proc.state]}`}>{proc.state}</td>
              <td className={CELL}>{proc.arrival}</td>
              <td className={CELL}>{proc.burst}</td>
              <td className={CELL}>{proc.remaining}</td>
              <td className={CELL}>{proc.priority}</td>
              <td className={CELL}>{proc.first_run ?? "-"}</td>
              <td className={CELL}>{proc.finish ?? "-"}</td>
              <td className={CELL}>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => onKill(proc.pid)}
                  aria-label={`Kill pid ${proc.pid}`}
                  className={BUTTON}
                >
                  Kill
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Log({ transitions }: { transitions: Transition[] }) {
  const lines = transitions.map(
    (entry, index) => `${index + 1}: pid ${entry.pid} ${entry.from} -> ${entry.to} (${entry.reason})`,
  );

  return (
    <section aria-label="Transitions">
      <h3 className="font-semibold">Transitions</h3>
      <pre data-log className="mt-2 max-h-72 overflow-auto rounded border border-line p-3 font-mono text-sm [scrollbar-color:var(--line)_var(--page)]">
        {lines.join("\n") || "LOG: empty"}
      </pre>
    </section>
  );
}

export default function Overview({ active }: { active: boolean }) {
  const [processes, setProcesses] = useState<Pcb[]>([]);
  const [transitions, setTransitions] = useState<Transition[]>([]);
  const [path, setPath] = useState("workloads/sample.csv");
  const [spawn, setSpawn] = useState(NO_SPAWN);
  const [pid, setPid] = useState("");
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  async function refresh() {
    const [table, log] = await Promise.all([api.processes(), api.log()]);
    setProcesses(table.processes);
    setTransitions(log.transitions);
  }

  useEffect(() => {
    if (active) {
      setProblem("");
      refresh().catch((error) => setProblem(describe(error)));
    }
  }, [active]);

  async function act(action: () => Promise<unknown>) {
    setBusy(true);
    setProblem("");
    try {
      await action();
      await refresh();
    } catch (error) {
      setProblem(describe(error));
    }
    setBusy(false);
  }

  function submit(action: () => Promise<unknown>) {
    return (event: FormEvent) => {
      event.preventDefault();
      act(action);
    };
  }

  return (
    <div className="mt-4 flex flex-col gap-4">
      <form name="load" onSubmit={submit(() => api.load({ path }))} className="flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 text-sm">
          Workload file
          <input name="path" value={path} onChange={(event) => setPath(event.target.value)} className={`w-72 ${FIELD}`} />
        </label>
        <button type="submit" disabled={busy} className={BUTTON}>
          Load
        </button>
        <button type="button" name="reset" disabled={busy} onClick={() => act(api.reset)} className={BUTTON}>
          Reset
        </button>
      </form>
      <form name="spawn" onSubmit={submit(() => api.spawn(spawn))} className="flex flex-wrap items-center gap-2">
        {SPAWN_FIELDS.map((field) => (
          <label key={field} className="flex items-center gap-2 text-sm">
            {field}
            <input
              name={field}
              value={spawn[field]}
              onChange={(event) => setSpawn({ ...spawn, [field]: event.target.value })}
              className={`w-24 ${FIELD}`}
            />
          </label>
        ))}
        <button type="submit" disabled={busy} className={BUTTON}>
          Spawn
        </button>
      </form>
      <form name="kill" onSubmit={submit(() => api.kill(pid))} className="flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-2 text-sm">
          pid
          <input name="pid" value={pid} onChange={(event) => setPid(event.target.value)} className={`w-24 ${FIELD}`} />
        </label>
        <button type="submit" disabled={busy} className={BUTTON}>
          Kill pid
        </button>
      </form>
      {problem && (
        <p role="alert" className="font-mono text-sm text-bad">
          {problem}
        </p>
      )}
      <ProcessRows processes={processes} busy={busy} onKill={(pid) => act(() => api.kill(pid))} />
      {processes.length === 0 && <p className="text-sm text-muted-foreground">No processes. Load a workload or spawn one.</p>}
      <Log transitions={transitions} />
    </div>
  );
}
