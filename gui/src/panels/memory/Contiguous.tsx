"use client";

import { useEffect, useId, useState, type FormEvent } from "react";
import { ErrorText, Field, RunButton, Section } from "@/components/kit/kit";
import { useRun } from "@/components/kit/run";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { api, ApiError, type MemoryMap } from "@/lib/api";
import { errorText } from "@/lib/errors";
import { pidColor, pidTextColor } from "@/lib/colors";
import { number } from "./parse";

function owner(pid: number | null) {
  return pid === null ? "HOLE" : `P${pid}`;
}

function Bar({ map }: { map: MemoryMap }) {
  return (
    <div className="overflow-x-auto pb-1 [scrollbar-color:var(--border)_transparent]">
      <div className="flex min-w-xl">
        {map.regions.map((region, index) => (
          <div
            key={region.start}
            className="min-w-0"
            style={{ width: `${((region.end - region.start) / map.size_kb) * 100}%` }}
          >
            <div
              data-region={`${region.start}-${owner(region.pid)}-${region.end}`}
              title={`${owner(region.pid)}: ${region.start} to ${region.end} KB`}
              className={
                region.pid === null
                  ? "overflow-hidden rounded-sm border border-dashed border-input py-2 text-center font-mono text-xs text-muted-foreground"
                  : "overflow-hidden rounded-sm border border-background py-2 text-center font-mono text-xs"
              }
              style={region.pid === null ? undefined : { background: pidColor(region.pid), color: pidTextColor(region.pid) }}
            >
              {owner(region.pid)}
            </div>
            <div className="flex justify-between font-mono text-xs text-muted-foreground tabular-nums">
              <span>{region.start}</span>
              {index === map.regions.length - 1 && <span>{region.end}</span>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function Contiguous({ active }: { active: boolean }) {
  const [map, setMap] = useState<MemoryMap | null>(null);
  const [size, setSize] = useState("100");
  const [pid, setPid] = useState("1");
  const [kb, setKb] = useState("30");
  const [fit, setFit] = useState("first");
  const { busy, error, setError, run } = useRun();
  const id = useId();

  useEffect(() => {
    if (active) {
      setError("");
      api.mem().then(setMap, (problem) => {
        setMap(null);
        setError(problem instanceof ApiError && problem.code === "E06" ? "" : errorText(problem));
      });
    }
  }, [active, setError]);

  async function apply(action: () => Promise<MemoryMap>) {
    const next = await run(action);
    if (next) {
      setMap(next);
    }
  }

  function submit(action: () => Promise<MemoryMap>) {
    return (event: FormEvent) => {
      event.preventDefault();
      apply(action);
    };
  }

  const lines = map ? map.text.split("\n") : [];

  return (
    <Section title="Contiguous">
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <form name="init" onSubmit={submit(() => api.memInit(number(size)))} className="flex items-end gap-2">
          <Field label="Size KB" htmlFor={`${id}-size`}>
            <Input id={`${id}-size`} name="size-kb" value={size} onChange={(e) => setSize(e.target.value)} className="h-8 w-24 font-mono tabular-nums" />
          </Field>
          <RunButton type="submit" variant="outline" busy={busy} shortcut="Enter">
            Init
          </RunButton>
        </form>
        <form name="malloc" onSubmit={submit(() => api.malloc(number(pid), number(kb), fit))} className="flex flex-wrap items-end gap-2">
          <Field label="PID" htmlFor={`${id}-pid`}>
            <Input id={`${id}-pid`} name="pid" value={pid} onChange={(e) => setPid(e.target.value)} className="h-8 w-20 font-mono tabular-nums" />
          </Field>
          <Field label="KB" htmlFor={`${id}-kb`}>
            <Input id={`${id}-kb`} name="kb" value={kb} onChange={(e) => setKb(e.target.value)} className="h-8 w-20 font-mono tabular-nums" />
          </Field>
          <Field label="Fit" htmlFor={`${id}-fit`}>
            <NativeSelect id={`${id}-fit`} name="fit" size="sm" value={fit} onChange={(e) => setFit(e.target.value)}>
              <NativeSelectOption>first</NativeSelectOption>
              <NativeSelectOption>best</NativeSelectOption>
              <NativeSelectOption>worst</NativeSelectOption>
            </NativeSelect>
          </Field>
          <RunButton type="submit" busy={busy} shortcut="Enter">
            Malloc
          </RunButton>
          <Button type="button" name="free" variant="outline" size="sm" disabled={busy} onClick={() => apply(() => api.free(number(pid)))}>
            Free PID
          </Button>
        </form>
      </div>
      <ErrorText text={error} className="mt-2" />
      {!map && <p className="mt-3 text-muted-foreground">Memory is not initialised.</p>}
      {map && (
        <div className="mt-3 flex flex-col gap-3">
          <Bar map={map} />
          <ul className="flex flex-col font-mono text-sm tabular-nums">
            {map.regions.map((region, index) => (
              <li key={region.start} className="flex h-8 items-center gap-3 border-b last:border-b-0">
                <span className="w-48">{lines[index]}</span>
                {region.pid !== null && (
                  <Button type="button" variant="outline" size="xs" onClick={() => apply(() => api.free(region.pid!))}>
                    Free P{region.pid}
                  </Button>
                )}
              </li>
            ))}
          </ul>
          <p data-metric="frag" className="font-mono text-sm tabular-nums">
            {lines.at(-1)}
          </p>
        </div>
      )}
    </Section>
  );
}
