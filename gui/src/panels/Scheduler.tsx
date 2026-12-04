"use client";

import { useId, useState, type FormEvent } from "react";
import { Compare } from "@/components/gantt/compare";
import { GanttView } from "@/components/gantt/gantt-view";
import { Empty, ErrorText, Field, RunButton, Section } from "@/components/kit/kit";
import { useRun } from "@/components/kit/run";
import { Input } from "@/components/ui/input";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, type ScheduleResult } from "@/lib/api";
import { cn } from "@/lib/utils";

const ALGORITHMS = ["fcfs", "sjf", "srtf", "rr", "priority", "mlfq"];
const COLUMNS = ["CT", "TAT", "WT", "RT"] as const;
const HEAD = "sticky top-0 border-b bg-card px-3 py-1.5 font-sans text-xs font-medium text-muted-foreground";
const CELL = "px-3 py-1 text-right";

function runLabel(result: ScheduleResult) {
  return result.quantum === null ? result.algo : `${result.algo} ${result.quantum}`;
}

function Metrics({ result }: { result: ScheduleResult }) {
  const summary = result.text.split("\n").at(-1);

  return (
    <Section title="Metrics">
      <div className="grid gap-3">
        <div className="max-h-96 overflow-auto rounded-md border">
          <table className="w-full font-mono text-sm tabular-nums">
            <thead>
              <tr>
                {["PID", ...COLUMNS].map((column) => (
                  <th key={column} scope="col" className={cn(HEAD, column === "PID" ? "text-left" : "text-right")}>
                    {column}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {result.rows.map((row) => (
                <tr key={row.pid} className="border-b last:border-b-0">
                  <td data-metric={`${row.pid}-PID`} className="px-3 py-1 text-left">
                    {row.name}
                  </td>
                  {COLUMNS.map((column) => (
                    <td key={column} data-metric={`${row.pid}-${column}`} className={CELL}>
                      {row[column.toLowerCase() as Lowercase<typeof column>]}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p data-metric="summary" className="font-mono text-xs break-words tabular-nums">
          {summary}
        </p>
      </div>
    </Section>
  );
}

function SingleRun() {
  const ids = { algo: useId(), quantum: useId() };
  const [algo, setAlgo] = useState("fcfs");
  const [quantum, setQuantum] = useState("4");
  const [preempt, setPreempt] = useState(false);
  const [aging, setAging] = useState(false);
  const [result, setResult] = useState<ScheduleResult | null>(null);
  const [count, setCount] = useState(0);
  const { busy, error, run } = useRun();

  async function submit(event: FormEvent) {
    event.preventDefault();
    setResult(null);
    const next = await run(() =>
      api.sched({
        algo,
        quantum: algo === "rr" && quantum.trim() ? quantum.trim() : null,
        preempt: algo === "priority" && preempt,
        aging: algo === "priority" && aging,
      }),
    );
    if (next) {
      setResult(next);
      setCount((value) => value + 1);
    }
  }

  return (
    <div className="grid items-start gap-4 xl:grid-cols-[15rem_minmax(0,1fr)]">
      <Section title="Run">
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3 xl:flex-col xl:items-stretch">
          <Field label="Algorithm" htmlFor={ids.algo}>
            <NativeSelect
              id={ids.algo}
              name="algo"
              size="sm"
              value={algo}
              onChange={(event) => setAlgo(event.target.value)}
              className="w-36 font-mono xl:w-full"
            >
              {ALGORITHMS.map((name) => (
                <NativeSelectOption key={name} value={name}>
                  {name}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          </Field>
          {algo === "rr" ? (
            <Field label="Quantum" htmlFor={ids.quantum}>
              <Input
                id={ids.quantum}
                name="quantum"
                inputMode="numeric"
                value={quantum}
                onChange={(event) => setQuantum(event.target.value)}
                className="h-8 w-24 font-mono xl:w-full"
              />
            </Field>
          ) : null}
          {algo === "priority" ? (
            <div className="flex flex-wrap gap-x-4 gap-y-2 py-1.5 font-mono text-xs">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  name="preempt"
                  checked={preempt}
                  onChange={(event) => setPreempt(event.target.checked)}
                  className="size-4 rounded-sm"
                />
                --preempt
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  name="aging"
                  checked={aging}
                  onChange={(event) => setAging(event.target.checked)}
                  className="size-4 rounded-sm"
                />
                --aging
              </label>
            </div>
          ) : null}
          <RunButton type="submit" busy={busy} shortcut="Enter" className="xl:self-start">
            Run
          </RunButton>
        </form>
        <ErrorText text={error} className="mt-3" />
      </Section>
      <div className="grid min-w-0 gap-4">
        {result ? (
          <>
            <GanttView key={count} runs={[{ id: "run", label: runLabel(result), segments: result.gantt }]} mark />
            <Metrics result={result} />
          </>
        ) : busy ? (
          <Skeleton className="h-64 w-full" />
        ) : error ? null : (
          <Empty text="Runs on the processes loaded in the shell." />
        )}
      </div>
    </div>
  );
}

export default function Scheduler() {
  return (
    <Tabs defaultValue="run" className="gap-4">
      <TabsList>
        <TabsTrigger value="run">Run</TabsTrigger>
        <TabsTrigger value="compare">Compare</TabsTrigger>
      </TabsList>
      <TabsContent value="run" forceMount tabIndex={-1} className="data-[state=inactive]:hidden">
        <SingleRun />
      </TabsContent>
      <TabsContent value="compare" forceMount tabIndex={-1} className="data-[state=inactive]:hidden">
        <Compare />
      </TabsContent>
    </Tabs>
  );
}
