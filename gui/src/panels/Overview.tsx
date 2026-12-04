"use client";

import { useEffect, useId, useState, type FormEvent } from "react";
import { DataTable, type DataColumn } from "@/components/data-table/data-table";
import { ErrorText, Field, RunButton, Section } from "@/components/kit/kit";
import { useRun } from "@/components/kit/run";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, type Pcb, type Transition } from "@/lib/api";
import { pidColor } from "@/lib/colors";
import { cn } from "@/lib/utils";

const SPAWN_FIELDS = [
  ["name", "Name"],
  ["arrival", "Arrival"],
  ["burst", "Burst"],
  ["priority", "Priority"],
] as const;
const NO_SPAWN = { name: "", arrival: "", burst: "", priority: "" };
const TONES: Record<Pcb["state"], string> = {
  NEW: "text-muted-foreground",
  READY: "text-link",
  RUNNING: "text-good",
  WAITING: "text-foreground",
  TERMINATED: "text-bad",
};

function PidCell({ pid, text }: { pid: number; text: string }) {
  return (
    <span className="inline-flex items-center gap-2">
      <span aria-hidden className="size-2.5 rounded-full border border-foreground/20" style={{ background: pidColor(pid) }} />
      {text}
    </span>
  );
}

function StateBadge({ state }: { state: Pcb["state"] }) {
  return (
    <span className={cn("inline-flex h-5 items-center rounded-md border border-current/40 px-1.5 text-xs font-medium", TONES[state])}>
      {state}
    </span>
  );
}

function processColumns(busy: boolean, onKill: (pid: number) => void): DataColumn<Pcb>[] {
  return [
    { id: "pid", header: "PID", accessor: (p) => p.pid, numeric: true, cell: (p, text) => <PidCell pid={p.pid} text={text} /> },
    { id: "name", header: "NAME", accessor: (p) => p.name },
    { id: "state", header: "STATE", accessor: (p) => p.state, cell: (p) => <StateBadge state={p.state} /> },
    { id: "arrival", header: "ARR", accessor: (p) => p.arrival, numeric: true },
    { id: "burst", header: "BURST", accessor: (p) => p.burst, numeric: true },
    { id: "remaining", header: "REM", accessor: (p) => p.remaining, numeric: true },
    { id: "priority", header: "PRIO", accessor: (p) => p.priority, numeric: true },
    { id: "first", header: "FIRST", accessor: (p) => p.first_run ?? "-", numeric: true },
    { id: "finish", header: "FINISH", accessor: (p) => p.finish ?? "-", numeric: true },
    {
      id: "action",
      header: "Action",
      align: "right",
      cell: (p) => (
        <Button type="button" variant="outline" size="xs" disabled={busy} onClick={() => onKill(p.pid)} aria-label={`Kill pid ${p.pid}`}>
          Kill
        </Button>
      ),
    },
  ];
}

function Log({ transitions }: { transitions: Transition[] }) {
  const lines = transitions.map(
    (entry, index) => `${index + 1}: pid ${entry.pid} ${entry.from} -> ${entry.to} (${entry.reason})`,
  );
  return (
    <Section title="Transitions" aria-label="Transitions" flush>
      <pre data-log className="max-h-[480px] overflow-auto p-3 [scrollbar-color:var(--input)_var(--background)] font-mono text-xs leading-5 tabular-nums">
        {lines.join("\n") || "LOG: empty"}
      </pre>
    </Section>
  );
}

export default function Overview({ active }: { active: boolean }) {
  const [processes, setProcesses] = useState<Pcb[]>([]);
  const [transitions, setTransitions] = useState<Transition[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [path, setPath] = useState("workloads/sample.csv");
  const [spawn, setSpawn] = useState(NO_SPAWN);
  const [pid, setPid] = useState("");
  const [doing, setDoing] = useState("");
  const { busy, error, run } = useRun();
  const id = useId();

  async function refresh() {
    const [table, log] = await Promise.all([api.processes(), api.log()]);
    setProcesses(table.processes);
    setTransitions(log.transitions);
    setLoaded(true);
  }

  useEffect(() => {
    if (active) {
      run(refresh);
    }
  }, [active, run]);

  function act(form: string, action: () => Promise<unknown>) {
    setDoing(form);
    return run(async () => {
      await action();
      await refresh();
    });
  }

  function submit(form: string, action: () => Promise<unknown>) {
    return (event: FormEvent) => {
      event.preventDefault();
      act(form, action);
    };
  }

  const columns = processColumns(busy, (target) => act("row", () => api.kill(target)));

  return (
    <div className="flex min-w-0 flex-col gap-3">
      <Section>
        <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
          <form name="load" onSubmit={submit("load", () => api.load({ path }))} className="flex flex-wrap items-end gap-2">
            <Field label="Workload file" htmlFor={`${id}-path`} className="w-64 max-w-full">
              <Input id={`${id}-path`} name="path" value={path} onChange={(event) => setPath(event.target.value)} className="h-8 font-mono" />
            </Field>
            <RunButton type="submit" busy={busy && doing === "load"} disabled={busy} shortcut="Enter">
              Load
            </RunButton>
            <Button type="button" name="reset" variant="outline" size="sm" disabled={busy} onClick={() => act("reset", api.reset)}>
              Reset
            </Button>
          </form>
          <form name="spawn" onSubmit={submit("spawn", () => api.spawn(spawn))} className="flex flex-wrap items-end gap-2">
            {SPAWN_FIELDS.map(([field, label]) => (
              <Field key={field} label={label} htmlFor={`${id}-${field}`} className={field === "name" ? "w-28" : "w-20"}>
                <Input
                  id={`${id}-${field}`}
                  name={field}
                  value={spawn[field]}
                  onChange={(event) => setSpawn({ ...spawn, [field]: event.target.value })}
                  className="h-8 font-mono"
                />
              </Field>
            ))}
            <RunButton type="submit" busy={busy && doing === "spawn"} disabled={busy} shortcut="Enter">
              Spawn
            </RunButton>
          </form>
          <form name="kill" onSubmit={submit("kill", () => api.kill(pid))} className="flex flex-wrap items-end gap-2">
            <Field label="PID" htmlFor={`${id}-pid`} className="w-20">
              <Input id={`${id}-pid`} name="pid" value={pid} onChange={(event) => setPid(event.target.value)} className="h-8 font-mono" />
            </Field>
            <RunButton type="submit" variant="outline" busy={busy && doing === "kill"} disabled={busy} shortcut="Enter">
              Kill pid
            </RunButton>
          </form>
        </div>
        <ErrorText text={error} className="mt-3" />
      </Section>
      <div className="grid min-w-0 items-start gap-3 2xl:grid-cols-[minmax(0,1fr)_28rem]">
        <DataTable
          label="Processes"
          title="Processes"
          columns={columns}
          data={processes}
          rowId={(p) => String(p.pid)}
          rowProps={(p) => ({ "data-pid": p.pid })}
          loading={!loaded && busy}
          empty="No processes"
          maxHeight={480}
        />
        <Log transitions={transitions} />
      </div>
    </div>
  );
}
