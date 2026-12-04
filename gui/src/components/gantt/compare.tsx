"use client";

import { useId, useState, type FormEvent } from "react";
import { Empty, ErrorText, Field, RunButton, Section } from "@/components/kit/kit";
import { useRun } from "@/components/kit/run";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { api, type ScheduleResult } from "@/lib/api";
import { cn } from "@/lib/utils";
import { GanttView } from "./gantt-view";

const ALGORITHMS = ["fcfs", "sjf", "srtf", "priority", "rr", "mlfq"];
const AVERAGES = [
  ["AVG WT", "AVG_WT"],
  ["AVG TAT", "AVG_TAT"],
  ["AVG RT", "AVG_RT"],
  ["Switches", "SWITCHES"],
] as const;
const HEAD = "sticky top-0 border-b bg-card px-3 py-1.5 font-sans text-xs font-medium text-muted-foreground";

interface Picked {
  label: string;
  result: ScheduleResult;
}

function summaryValues(result: ScheduleResult) {
  const summary = result.text.split("\n").at(-1) ?? "";
  return Object.fromEntries(summary.split(" ").map((pair) => pair.split("=")));
}

function Averages({ picked }: { picked: Picked[] }) {
  return (
    <Section title="Averages">
      <div className="overflow-auto rounded-md border">
        <table aria-label="Compare averages" className="w-full font-mono text-sm tabular-nums">
          <thead>
            <tr>
              <th scope="col" className={cn(HEAD, "text-left")}>
                Algorithm
              </th>
              {AVERAGES.map(([head]) => (
                <th key={head} scope="col" className={cn(HEAD, "text-right")}>
                  {head}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {picked.map(({ label, result }) => {
              const values = summaryValues(result);
              return (
                <tr key={label} data-cmp={label} className="border-b last:border-b-0">
                  <th scope="row" className="px-3 py-1 text-left font-normal">
                    {label}
                  </th>
                  {AVERAGES.map(([head, key]) => (
                    <td key={head} className="px-3 py-1 text-right">
                      {values[key]}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Section>
  );
}

export function Compare() {
  const ids = { algos: useId(), quantum: useId() };
  const [picks, setPicks] = useState<string[]>(["fcfs", "srtf", "rr"]);
  const [quantum, setQuantum] = useState("4");
  const [picked, setPicked] = useState<Picked[] | null>(null);
  const [count, setCount] = useState(0);
  const { busy, error, run } = useRun();
  const chosen = ALGORITHMS.filter((algo) => picks.includes(algo));

  async function submit(event: FormEvent) {
    event.preventDefault();
    setPicked(null);
    const next = await run(async () => {
      const out: Picked[] = [];
      for (const algo of chosen) {
        const result = await api.sched({ algo, quantum: algo === "rr" && quantum.trim() ? quantum.trim() : null });
        out.push({ label: result.quantum === null ? algo : `${algo} ${result.quantum}`, result });
      }
      return out;
    });
    if (next) {
      setPicked(next);
      setCount((value) => value + 1);
    }
  }

  return (
    <div className="grid items-start gap-4 xl:grid-cols-[15rem_minmax(0,1fr)]">
      <Section title="Compare">
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3 xl:flex-col xl:items-stretch">
          <div className="grid min-w-0 gap-1.5">
            <Label id={ids.algos} className="text-xs font-normal text-muted-foreground">
              Algorithms
            </Label>
            <ToggleGroup
              type="multiple"
              variant="outline"
              size="sm"
              value={picks}
              onValueChange={setPicks}
              aria-labelledby={ids.algos}
              spacing={1}
              className="flex-wrap"
            >
              {ALGORITHMS.map((algo) => (
                <ToggleGroupItem
                  key={algo}
                  value={algo}
                  className="font-mono text-xs data-[state=on]:border-primary data-[state=on]:bg-primary data-[state=on]:text-primary-foreground"
                >
                  {algo}
                </ToggleGroupItem>
              ))}
            </ToggleGroup>
          </div>
          {picks.includes("rr") ? (
            <Field label="Quantum" htmlFor={ids.quantum}>
              <Input
                id={ids.quantum}
                name="compare-quantum"
                inputMode="numeric"
                value={quantum}
                onChange={(event) => setQuantum(event.target.value)}
                className="h-8 w-24 font-mono xl:w-full"
              />
            </Field>
          ) : null}
          <RunButton type="submit" busy={busy} disabled={chosen.length < 2} shortcut="Enter" className="xl:self-start">
            Compare
          </RunButton>
        </form>
        <ErrorText text={error} className="mt-3" />
      </Section>
      <div className="grid min-w-0 gap-4">
        {picked ? (
          <>
            <GanttView
              key={count}
              mode="cpu"
              runs={picked.map(({ label, result }) => ({ id: label, label, segments: result.gantt }))}
            />
            <Averages picked={picked} />
          </>
        ) : busy ? (
          <Skeleton className="h-64 w-full" />
        ) : error ? null : (
          <Empty text="Pick 2 to 6 algorithms." />
        )}
      </div>
    </div>
  );
}
