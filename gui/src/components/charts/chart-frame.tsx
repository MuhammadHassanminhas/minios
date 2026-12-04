"use client";

import { useState, type ReactNode } from "react";
import { Table2 } from "lucide-react";
import { Section } from "@/components/kit/kit";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export interface ChartRow {
  id: string;
  cells: string[];
}

interface ChartFrameProps {
  title: string;
  dataLabel: string;
  columns: string[];
  rows: ChartRow[];
  numericFrom: number;
  children: ReactNode;
}

function ChartData({ label, columns, rows, numericFrom, shown }: Omit<ChartFrameProps, "title" | "dataLabel" | "children"> & { label: string; shown: boolean }) {
  return (
    <div className={shown ? "max-h-80 overflow-auto border-t [scrollbar-color:var(--input)_var(--background)]" : "sr-only"}>
      <table aria-label={label} className="w-full border-separate border-spacing-0 text-sm">
        <thead>
          <tr>
            {columns.map((column, index) => (
              <th
                key={column}
                scope="col"
                className={cn(
                  "sticky top-0 h-8 border-b bg-background px-3 text-left text-xs font-medium text-muted-foreground",
                  index >= numericFrom && "text-right",
                )}
              >
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id} data-point={row.id}>
              {row.cells.map((cell, index) => (
                <td
                  key={columns[index]}
                  data-col={columns[index]}
                  className={cn("h-7 border-b px-3 py-1", index >= numericFrom && "text-right font-mono tabular-nums")}
                >
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ChartFrame({ title, dataLabel, columns, rows, numericFrom, children }: ChartFrameProps) {
  const [shown, setShown] = useState(false);
  const toggle = (
    <Button type="button" variant="outline" size="sm" aria-pressed={shown} onClick={() => setShown(!shown)} className="aria-pressed:bg-accent">
      <Table2 />
      Data
    </Button>
  );
  return (
    <Section title={title} actions={toggle} flush>
      <div className="p-2">{children}</div>
      <ChartData label={dataLabel} columns={columns} rows={rows} numericFrom={numericFrom} shown={shown} />
    </Section>
  );
}
