"use client";

import { useId, useState, type FormEvent } from "react";
import { DataTable, type DataColumn } from "@/components/data-table/data-table";
import { ErrorText, Field, RunButton, Section } from "@/components/kit/kit";
import { useRun } from "@/components/kit/run";
import { Input } from "@/components/ui/input";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { api, type Advice, type AdviceRow, type Pcb } from "@/lib/api";

const NAMES: Record<string, string> = { fcfs: "FCFS", sjf: "SJF", srtf: "SRTF", priority: "Priority", rr: "RR" };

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

function rowKey(row: AdviceRow) {
  return `${row.algo}-${row.quantum ?? "-"}`;
}

function metric(id: string, accessor: (row: AdviceRow) => string | number, numeric = true): DataColumn<AdviceRow> {
  return { id, header: id, accessor, numeric, cellProps: () => ({ "data-metric": id }) };
}

const COLUMNS: DataColumn<AdviceRow>[] = [
  metric("ALGO", (row) => NAMES[row.algo], false),
  metric("QUANTUM", (row) => row.quantum ?? "-"),
  metric("AVG_WT", (row) => two(row.avg_wt)),
  metric("AVG_TAT", (row) => two(row.avg_tat)),
  metric("AVG_RT", (row) => two(row.avg_rt)),
  metric("SWITCHES", (row) => String(row.switches)),
  metric("MAX_WT", (row) => String(row.max_wt)),
  metric("DROPPED", (row) => row.dropped ?? "-", false),
];

function Result({ advice }: { advice: Advice }) {
  const lines = advice.text.split("\n");
  const line = (prefix: string) => lines.find((text) => text.startsWith(prefix));

  return (
    <Section aria-label="Recommendation">
      <div className="flex flex-col gap-3 font-mono text-sm">
        <p data-line="profile" className="text-xs break-words text-muted-foreground">
          {line("PROFILE:")}
        </p>
        <p data-line="recommend" className="text-lg font-semibold break-words">
          {line("RECOMMEND:")}
        </p>
        <ul className="flex flex-col gap-1 border-l-2 pl-3 text-xs">
          <li data-line="rank" className="break-words text-muted-foreground">
            {line("RANK BY ")}
          </li>
          <li data-line="runner-up" className="break-words">
            {line("RUNNER_UP:")}
          </li>
          <li data-line="trade-off" className="break-words">
            TRADE_OFF: {advice.trade_off}
          </li>
          {advice.starvation.map((warning) => (
            <li key={warning} data-line="starvation" className="break-words text-bad">
              {warning}
            </li>
          ))}
        </ul>
      </div>
    </Section>
  );
}

export default function Advisor() {
  const [source, setSource] = useState("file");
  const [path, setPath] = useState("workloads/sample.csv");
  const [advice, setAdvice] = useState<Advice | null>(null);
  const { busy, error, run } = useRun();
  const sourceId = useId();
  const pathId = useId();
  const invalid = source === "file" && path.trim() === "";

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (invalid) {
      return;
    }
    setAdvice(null);
    const reply = await run(async () => {
      const body = source === "file" ? { path } : { csv: toCsv((await api.processes()).processes) };
      return api.advise(body);
    });
    setAdvice(reply ?? null);
  }

  return (
    <div className="flex flex-col gap-4">
      <Section>
        <form name="advise" onSubmit={submit} className="flex flex-wrap items-end gap-3">
          <Field label="Source" htmlFor={sourceId}>
            <NativeSelect id={sourceId} name="source" size="sm" value={source} onChange={(event) => setSource(event.target.value)}>
              <NativeSelectOption value="file">workload file</NativeSelectOption>
              <NativeSelectOption value="current">current processes</NativeSelectOption>
            </NativeSelect>
          </Field>
          {source === "file" ? (
            <Field label="Path" htmlFor={pathId} className="w-full sm:w-72">
              <Input
                id={pathId}
                name="path"
                list="workload-files"
                value={path}
                onChange={(event) => setPath(event.target.value)}
                spellCheck={false}
                aria-invalid={invalid || undefined}
                className="h-8 font-mono"
              />
              <datalist id="workload-files">
                <option value="workloads/sample.csv" />
                <option value="workloads/starve.csv" />
              </datalist>
            </Field>
          ) : null}
          <RunButton type="submit" busy={busy} disabled={invalid} shortcut="Enter">
            Advise
          </RunButton>
        </form>
        <ErrorText text={error} className="mt-2 text-sm" />
      </Section>
      {advice ? (
        <>
          <Result advice={advice} />
          <DataTable
            label="Advisor ranking"
            title="Ranking"
            columns={COLUMNS}
            data={advice.rows}
            rowId={rowKey}
            rowProps={(row) => ({ "data-adv": rowKey(row), className: row.dropped ? "text-muted-foreground" : undefined })}
            highlightedId={advice.recommend ? rowKey(advice.recommend) : null}
          />
        </>
      ) : null}
    </div>
  );
}
