export function csvField(text: string) {
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

export function toCsv(rows: string[][]) {
  return rows.map((row) => row.map(csvField).join(",")).join("\n");
}
