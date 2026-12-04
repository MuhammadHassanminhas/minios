"use client";

import { useMemo, useState, type HTMLAttributes, type KeyboardEvent, type ReactNode, type TdHTMLAttributes } from "react";
import {
  getCoreRowModel,
  getFilteredRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type SortingState,
  type VisibilityState,
} from "@tanstack/react-table";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { Section } from "@/components/kit/kit";
import { Skeleton } from "@/components/ui/skeleton";
import { TableBody, TableCell, TableFooter, TableHead, TableHeader } from "@/components/ui/table";
import { cn } from "@/lib/utils";
import { toCsv } from "./csv";
import { ColumnMenu, CopyButton, FilterBox } from "./toolbar";
import { cellText, nextSorting, sortByNumber, textMatches, type CellValue, type SortState } from "./values";

type DataAttrs = { [key: `data-${string}`]: string | number | boolean | undefined };
export type RowAttrs = HTMLAttributes<HTMLTableRowElement> & DataAttrs;
export type CellAttrs = TdHTMLAttributes<HTMLTableCellElement> & DataAttrs;

export interface DataColumn<T> {
  id: string;
  header: string;
  accessor?: (row: T) => CellValue;
  numeric?: boolean;
  align?: "left" | "right";
  sortable?: boolean;
  cell?: (row: T, text: string) => ReactNode;
  cellProps?: (row: T) => CellAttrs;
}

export interface SummaryRow {
  id: string;
  cells: Record<string, CellValue>;
  rowProps?: RowAttrs;
  cellProps?: Record<string, CellAttrs>;
}

export interface DataTableProps<T> {
  label: string;
  columns: DataColumn<T>[];
  data: T[];
  title?: ReactNode;
  rowId?: (row: T, index: number) => string;
  rowProps?: (row: T) => RowAttrs;
  summaryRows?: SummaryRow[];
  highlightedId?: string | null;
  onRowHover?: (row: T | null) => void;
  onRowClick?: (row: T) => void;
  maxHeight?: number | string;
  empty?: ReactNode;
  loading?: boolean;
  actions?: ReactNode;
  className?: string;
}

const FILTER_FROM = 8;

function toDef<T>(column: DataColumn<T>): ColumnDef<T> {
  const { id, header, accessor } = column;
  if (!accessor) {
    return { id, header, enableSorting: false };
  }
  return {
    id,
    header,
    accessorFn: (row) => accessor(row),
    enableSorting: column.sortable !== false,
    sortingFn: column.numeric ? sortByNumber : "alphanumeric",
  };
}

function isRight(column: Pick<DataColumn<unknown>, "numeric" | "align">) {
  return Boolean(column.numeric || column.align === "right");
}

function alignClass(column: Pick<DataColumn<unknown>, "numeric" | "align">) {
  return cn(isRight(column) && "text-right", column.numeric && "font-mono tabular-nums");
}

function ariaSort(sorted: SortState) {
  return sorted === "asc" ? "ascending" : sorted === "desc" ? "descending" : "none";
}

function SortIcon({ sorted }: { sorted: SortState }) {
  if (sorted === "asc") {
    return <ArrowUp className="size-3.5" />;
  }
  if (sorted === "desc") {
    return <ArrowDown className="size-3.5" />;
  }
  return <ArrowUpDown className="size-3.5 opacity-0 transition-opacity duration-150 ease-out group-hover:opacity-50 group-focus-visible:opacity-50" />;
}

function pressRow(event: KeyboardEvent<HTMLTableRowElement>, action: () => void) {
  if (event.target === event.currentTarget && (event.key === "Enter" || event.key === " ")) {
    event.preventDefault();
    action();
  }
}

export function DataTable<T>(props: DataTableProps<T>) {
  const { label, columns, data, title, rowId, rowProps, summaryRows = [], highlightedId } = props;
  const { onRowHover, onRowClick, maxHeight, empty = "No rows", loading, actions, className } = props;
  const [sorting, setSorting] = useState<SortingState>([]);
  const [visibility, setVisibility] = useState<VisibilityState>({});
  const [query, setQuery] = useState("");
  const filterable = data.length > FILTER_FROM;
  const specs = useMemo(() => new Map(columns.map((column) => [column.id, column])), [columns]);
  const defs = useMemo(() => columns.map(toDef), [columns]);
  const table = useReactTable({
    data,
    columns: defs,
    state: { sorting, columnVisibility: visibility, globalFilter: filterable ? query : "" },
    onSortingChange: setSorting,
    onColumnVisibilityChange: setVisibility,
    getRowId: rowId,
    globalFilterFn: (row, id, value: string) => textMatches(row.getValue(id), value),
    getColumnCanGlobalFilter: (column) => Boolean(column.accessorFn),
    getCoreRowModel: getCoreRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });
  const spec = (id: string) => specs.get(id) as DataColumn<T>;
  const visible = table.getVisibleLeafColumns();
  const exported = visible.filter((column) => spec(column.id).accessor);
  const rows = table.getRowModel().rows;
  const csv = () =>
    toCsv([
      exported.map((column) => spec(column.id).header),
      ...rows.map((row) => exported.map((column) => cellText(row.getValue(column.id)))),
      ...summaryRows.map((sum) => exported.map((column) => cellText(sum.cells[column.id]))),
    ]);
  const choices = table
    .getAllLeafColumns()
    .filter((column) => spec(column.id).accessor)
    .map((column) => ({ id: column.id, header: spec(column.id).header, visible: column.getIsVisible() }));
  const tools = (
    <>
      {filterable ? <FilterBox value={query} onChange={setQuery} shown={rows.length} total={data.length} /> : null}
      {actions}
      <ColumnMenu choices={choices} onToggle={(id, on) => table.getColumn(id)?.toggleVisibility(on)} />
      <CopyButton csv={csv} rows={rows.length} />
    </>
  );

  return (
    <Section title={title} actions={tools} flush className={className}>
      <div className="overflow-auto [scrollbar-color:var(--input)_var(--background)]" style={{ maxHeight }}>
        <table aria-label={label} className="w-full border-separate border-spacing-0 text-sm">
          <TableHeader>
            <tr>
              {visible.map((column) => {
                const sorted = column.getIsSorted();
                const sortable = column.getCanSort();
                const right = isRight(spec(column.id));
                return (
                  <TableHead
                    key={column.id}
                    scope="col"
                    aria-sort={sortable ? ariaSort(sorted) : undefined}
                    className={cn(
                      "sticky top-0 z-10 h-9 border-b bg-background px-3 text-xs text-muted-foreground",
                      right && "text-right",
                      sortable && "px-0",
                    )}
                  >
                    {sortable ? (
                      <button
                        type="button"
                        onClick={() => setSorting(nextSorting(column.id, sorted))}
                        className={cn(
                          "group flex h-9 w-full items-center gap-1 px-3 transition-colors duration-150 ease-out hover:text-foreground focus-visible:-outline-offset-2",
                          right && "flex-row-reverse",
                        )}
                      >
                        {spec(column.id).header}
                        <SortIcon sorted={sorted} />
                      </button>
                    ) : (
                      spec(column.id).header
                    )}
                  </TableHead>
                );
              })}
            </tr>
          </TableHeader>
          <TableBody>
            {loading && data.length === 0
              ? [0, 1, 2].map((index) => (
                  <tr key={index}>
                    <td colSpan={visible.length} className="border-b px-3 py-2">
                      <Skeleton className="h-4 w-full" />
                    </td>
                  </tr>
                ))
              : null}
            {!loading && rows.length === 0 ? (
              <tr>
                <td colSpan={visible.length} className="h-12 px-3 text-muted-foreground">
                  {data.length ? "No matching rows" : empty}
                </td>
              </tr>
            ) : null}
            {rows.map((row) => {
              const extra = rowProps?.(row.original) ?? {};
              const lit = highlightedId != null && row.id === highlightedId;
              return (
                <tr
                  key={row.id}
                  {...extra}
                  aria-current={lit || undefined}
                  tabIndex={onRowClick ? 0 : undefined}
                  onMouseEnter={onRowHover ? () => onRowHover(row.original) : undefined}
                  onMouseLeave={onRowHover ? () => onRowHover(null) : undefined}
                  onClick={onRowClick ? () => onRowClick(row.original) : undefined}
                  onKeyDown={onRowClick ? (event) => pressRow(event, () => onRowClick(row.original)) : undefined}
                  className={cn(
                    "transition-colors duration-150 ease-out hover:bg-muted/60 focus-visible:-outline-offset-2 [&:last-child>td]:border-b-0",
                    onRowClick && "cursor-pointer",
                    lit && "bg-accent",
                    extra.className,
                  )}
                >
                  {row.getVisibleCells().map((cell) => {
                    const column = spec(cell.column.id);
                    const text = cellText(cell.getValue());
                    const attrs = column.cellProps?.(row.original) ?? {};
                    return (
                      <TableCell
                        key={cell.id}
                        {...attrs}
                        className={cn("h-8 border-b px-3 py-1", alignClass(column), attrs.className)}
                      >
                        {column.cell ? column.cell(row.original, text) : text}
                      </TableCell>
                    );
                  })}
                </tr>
              );
            })}
          </TableBody>
          {summaryRows.length ? (
            <TableFooter className="sticky bottom-0 bg-transparent">
              {summaryRows.map((sum) => (
                <tr key={sum.id} {...sum.rowProps}>
                  {visible.map((column) => {
                    const attrs = sum.cellProps?.[column.id] ?? {};
                    return (
                      <TableCell
                        key={column.id}
                        {...attrs}
                        className={cn(
                          "h-8 border-t bg-muted px-3 py-1",
                          alignClass(spec(column.id)),
                          attrs.className,
                        )}
                      >
                        {cellText(sum.cells[column.id])}
                      </TableCell>
                    );
                  })}
                </tr>
              ))}
            </TableFooter>
          ) : null}
        </table>
      </div>
    </Section>
  );
}
