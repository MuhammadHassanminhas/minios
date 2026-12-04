import { useState } from "react";
import { api } from "@/lib/api";
import { FileTable, useFile, type FileRow } from "./Probe";

function Filter({
  name,
  rows,
  value,
  onChange,
}: {
  name: string;
  rows: FileRow[];
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="flex items-center gap-2">
      {name}
      <select
        name={name}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="rounded border border-line bg-page px-2 py-1 font-mono text-sm"
      >
        <option value="">all</option>
        {[...new Set(rows.map((row) => row[name]))].map((choice) => (
          <option key={choice} value={choice}>
            {choice}
          </option>
        ))}
      </select>
    </label>
  );
}

export default function Benchmark({ active }: { active: boolean }) {
  const { data, problem } = useFile(active, api.bench);
  const [workload, setWorkload] = useState("");
  const [algo, setAlgo] = useState("");
  const hidden = (row: FileRow) =>
    (workload !== "" && row.workload !== workload) || (algo !== "" && row.algo !== algo);

  return (
    <div className="mt-4 flex flex-col gap-4">
      {problem && (
        <p role="alert" className="font-mono text-sm text-bad">
          {problem}
        </p>
      )}
      {data && (
        <>
          <div className="flex flex-wrap items-center gap-4 text-sm">
            <Filter name="workload" rows={data.rows} value={workload} onChange={setWorkload} />
            <Filter name="algo" rows={data.rows} value={algo} onChange={setAlgo} />
            <span className="text-muted-foreground">
              {data.rows.filter((row) => !hidden(row)).length} of {data.rows.length} rows of results/bench.csv
            </span>
          </div>
          <FileTable
            label="Benchmark runs"
            rows={data.rows}
            attributes={(row) => ({
              "data-bench": `${row.workload}-${row.seed}-${row.algo}-${row.quantum || "-"}`,
            })}
            hide={hidden}
            empty="-"
          />
          <h3 className="font-semibold">results/summary.csv</h3>
          <FileTable
            label="Benchmark summary"
            rows={data.summary}
            attributes={(row) => ({
              "data-summary": `${row.workload}-${row.algo}-${row.quantum || "-"}-${row.metric}`,
            })}
            empty="-"
          />
        </>
      )}
      {!data && !problem && <p className="text-sm text-muted-foreground">Reading results.</p>}
    </div>
  );
}
