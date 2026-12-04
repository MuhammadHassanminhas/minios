import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";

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
          setData(null);
          setProblem(error instanceof ApiError ? `ERR ${error.code}: ${error.message}` : "not connected");
        }
      },
    );
    return () => {
      current = false;
    };
  }, [active, read]);

  return { data, problem };
}

export function FileTable({
  label,
  rows,
  attributes,
  hide,
  empty = "",
}: {
  label: string;
  rows: FileRow[];
  attributes: (row: FileRow) => Record<string, string>;
  hide?: (row: FileRow) => boolean;
  empty?: string;
}) {
  const columns = Object.keys(rows[0] ?? {});

  return (
    <div className="max-h-[60vh] overflow-auto [scrollbar-color:var(--line)_var(--page)]">
      <table aria-label={label} className="font-mono text-sm">
        <thead className="sticky top-0 bg-subtle">
          <tr>
            {columns.map((column) => (
              <th key={column} scope="col" className="border border-line px-2 py-1 text-left">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index} {...attributes(row)} hidden={hide?.(row)}>
              {columns.map((column) => (
                <td key={column} data-cell={column} className="border border-line px-2 py-1">
                  {row[column] || empty}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Probe({ active }: { active: boolean }) {
  const { data, problem } = useFile(active, api.probe);

  return (
    <div className="mt-4 flex flex-col gap-4">
      {problem && (
        <p role="alert" className="font-mono text-sm text-bad">
          {problem}
        </p>
      )}
      {data && (
        <>
          <p className="text-sm text-muted-foreground">results/probe.csv, {data.rows.length} rows (read only)</p>
          <FileTable
            label="Probe results"
            rows={data.rows}
            attributes={(row) => ({ "data-probe": `${row.run}-${row.pid}` })}
          />
          <h3 className="font-semibold">results/system.txt</h3>
          <pre data-system className="overflow-x-auto rounded border border-line p-3 text-sm">
            {data.system}
          </pre>
        </>
      )}
      {!data && !problem && <p className="text-sm text-muted-foreground">Reading results.</p>}
    </div>
  );
}
