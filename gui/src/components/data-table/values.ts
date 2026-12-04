import type { Row } from "@tanstack/react-table";

export type CellValue = string | number | null | undefined;

export function cellText(value: unknown) {
  return value === null || value === undefined ? "" : String(value);
}

export function toNumber(value: unknown) {
  if (typeof value === "number") {
    return value;
  }
  const text = cellText(value).trim();
  return text === "" ? Number.NaN : Number(text);
}

export function compareNumbers(a: unknown, b: unknown) {
  const x = toNumber(a);
  const y = toNumber(b);
  if (Number.isNaN(x) || Number.isNaN(y)) {
    return Number(Number.isNaN(x)) - Number(Number.isNaN(y));
  }
  return x - y;
}

export function sortByNumber<T>(a: Row<T>, b: Row<T>, id: string) {
  return compareNumbers(a.getValue(id), b.getValue(id));
}

export function textMatches(text: unknown, query: string) {
  return cellText(text).toLowerCase().includes(query.trim().toLowerCase());
}

export type SortState = false | "asc" | "desc";

export function nextSorting(id: string, now: SortState) {
  if (now === false) {
    return [{ id, desc: false }];
  }
  return now === "asc" ? [{ id, desc: true }] : [];
}
