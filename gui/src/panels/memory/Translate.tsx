"use client";

import { useId, useState, type FormEvent } from "react";
import { ErrorText, Field, RunButton, Section, Stat } from "@/components/kit/kit";
import { useRun } from "@/components/kit/run";
import { Input } from "@/components/ui/input";
import { api, type Translation } from "@/lib/api";
import { number, words } from "./parse";

export default function Translate() {
  const [size, setSize] = useState("1024");
  const [table, setTable] = useState("5 2 7");
  const [logical, setLogical] = useState("2100");
  const [result, setResult] = useState<(Translation & { split: string }) | null>(null);
  const { busy, error, run } = useRun();
  const id = useId();

  async function submit(event: FormEvent) {
    event.preventDefault();
    setResult(null);
    const request = { pagesize: number(size), table: words(table), logical: number(logical) };
    const reply = await run(() => api.translate(request));
    if (reply) {
      const split = `${request.logical} = page ${reply.page} × ${request.pagesize} + offset ${reply.offset}`;
      setResult({ ...reply, split });
    }
  }

  return (
    <Section title="Translate">
      <form name="translate" onSubmit={submit} className="flex flex-wrap items-end gap-2">
        <Field label="Page size" htmlFor={`${id}-size`}>
          <Input id={`${id}-size`} name="page-size" value={size} onChange={(e) => setSize(e.target.value)} className="h-8 w-24 font-mono tabular-nums" />
        </Field>
        <Field label="Page table" htmlFor={`${id}-table`} className="min-w-40 flex-1">
          <Input id={`${id}-table`} name="page-table" value={table} onChange={(e) => setTable(e.target.value)} className="h-8 font-mono tabular-nums" />
        </Field>
        <Field label="Logical address" htmlFor={`${id}-logical`}>
          <Input id={`${id}-logical`} name="logical-address" value={logical} onChange={(e) => setLogical(e.target.value)} className="h-8 w-28 font-mono tabular-nums" />
        </Field>
        <RunButton type="submit" busy={busy} shortcut="Enter">
          Translate
        </RunButton>
      </form>
      <ErrorText text={error} className="mt-2" />
      {result && (
        <div className="mt-3 flex flex-col gap-2">
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Stat label="Page" value={result.page} data-field="page" />
            <Stat label="Offset" value={result.offset} data-field="offset" />
            <Stat label="Frame" value={result.frame ?? "-"} data-field="frame" className={result.valid ? undefined : "text-bad"} />
            <Stat label="Physical" value={result.physical ?? "-"} data-field="physical" className={result.valid ? undefined : "text-bad"} />
          </dl>
          <p className="font-mono text-xs text-muted-foreground tabular-nums">{result.split}</p>
          <p data-metric="translation" className={result.valid ? "font-mono text-sm" : "font-mono text-sm text-bad"}>
            {result.text}
          </p>
        </div>
      )}
    </Section>
  );
}
