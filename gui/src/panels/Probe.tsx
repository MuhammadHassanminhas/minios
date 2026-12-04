"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import { ProbeChart } from "@/components/charts/probe-chart";
import { DataTable, type DataColumn, type RowAttrs } from "@/components/data-table/data-table";
import { ErrorText, Section } from "@/components/kit/kit";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import { announce, errorText } from "@/lib/errors";

export type FileRow = Record<string, string>;

export function useFile<T>(active: boolean, read: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    if (!active) {
      return;
    }
    let current = true;
    read().then(
      (reply) => {
        if (current) {
          setData(reply);
          setProblem("");
        }
      },
      (error) => {
        if (current) {
          const text = errorText(error);
          setData(null);
          setProblem(text);
          announce(text);
        }
      },
    );
    return () => {
      current = false;
    };
  }, [active, read]);

  return { data, problem };
}

function isNumber(text: string) {
  return text.trim() !== "" && !Number.isNaN(Number(text));
}

export function fileColumns(rows: FileRow[], empty = ""): DataColumn<FileRow>[] {
  return Object.keys(rows[0] ?? {}).map((column) => ({
    id: column,
    header: column,
    accessor: (row) => row[column] || empty,
    numeric: rows.every((row) => row[column] === "" || isNumber(row[column])),
    cellProps: () => ({ "data-cell": column }),
  }));
}

export function FileTable({
  label,
  title,
  rows,
  all,
  attributes,
  empty,
  actions,
}: {
  label: string;
  title: string;
  rows: FileRow[];
  all?: FileRow[];
  attributes: (row: FileRow) => RowAttrs;
  empty?: string;
  actions?: ReactNode;
}) {
  const columns = useMemo(() => fileColumns(all ?? rows, empty), [all, rows, empty]);
  return (
    <DataTable
      label={label}
      title={title}
      columns={columns}
      data={rows}
      rowProps={attributes}
      maxHeight="60vh"
      actions={actions}
      empty="No rows"
    />
  );
}

export function Reading() {
  return (
    <div className="flex flex-col gap-2" aria-busy>
      <Skeleton className="h-9 w-full" />
      <Skeleton className="h-64 w-full" />
    </div>
  );
}

export default function Probe({ active }: { active: boolean }) {
  const { data, problem } = useFile(active, api.probe);

  return (
    <div className="flex flex-col gap-4">
      <ErrorText text={problem} className="text-sm" />
      {data ? (
        <>
          <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <ProbeChart rows={data.rows} />
            <Section title="system.txt" flush>
              <pre data-system className="max-h-80 overflow-auto p-3 font-mono text-xs leading-5 [scrollbar-color:var(--input)_var(--background)]">
                {data.system}
              </pre>
            </Section>
          </div>
          <FileTable
            label="Probe results"
            title={`probe.csv · ${data.rows.length} rows`}
            rows={data.rows}
            attributes={(row) => ({ "data-probe": `${row.run}-${row.pid}` })}
          />
        </>
      ) : null}
      {!data && !problem ? <Reading /> : null}
    </div>
  );
}
