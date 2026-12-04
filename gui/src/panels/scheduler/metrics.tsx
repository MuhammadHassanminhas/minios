"use client";

import { DataTable, type DataColumn, type SummaryRow } from "@/components/data-table/data-table";
import type { ScheduleResult } from "@/lib/api";

type Row = ScheduleResult["rows"][number];

const KEYS = ["ct", "tat", "wt", "rt"] as const;

const COLUMNS: DataColumn<Row>[] = [
  {
    id: "PID",
    header: "PID",
    accessor: (row) => row.name,
    cellProps: (row) => ({ "data-metric": `${row.pid}-PID`, className: "font-mono tabular-nums" }),
  },
  ...KEYS.map(
    (key): DataColumn<Row> => ({
      id: key.toUpperCase(),
      header: key.toUpperCase(),
      accessor: (row) => row[key],
      numeric: true,
      cellProps: (row) => ({ "data-metric": `${row.pid}-${key.toUpperCase()}` }),
    }),
  ),
];

function averages(summary: string): SummaryRow {
  const values = Object.fromEntries(summary.split(" ").map((pair) => pair.split("=")));
  return {
    id: "avg",
    cells: { PID: "Avg", CT: "", TAT: values.AVG_TAT, WT: values.AVG_WT, RT: values.AVG_RT },
    cellProps: { PID: { className: "font-mono" } },
  };
}

interface MetricsProps {
  result: ScheduleResult;
  highlight: number | null;
  onHover: (pid: number | null) => void;
}

export function Metrics({ result, highlight, onHover }: MetricsProps) {
  const summary = result.text.split("\n").at(-1) ?? "";

  return (
    <div className="grid min-w-0 gap-2">
      <DataTable
        title="Metrics"
        label="Metrics"
        columns={COLUMNS}
        data={result.rows}
        rowId={(row) => String(row.pid)}
        rowProps={(row) => ({ "data-pid": row.pid })}
        summaryRows={[averages(summary)]}
        highlightedId={highlight === null ? null : String(highlight)}
        onRowHover={(row) => onHover(row ? row.pid : null)}
        maxHeight="24rem"
      />
      <p data-metric="summary" className="px-1 font-mono text-xs break-words tabular-nums">
        {summary}
      </p>
    </div>
  );
}
