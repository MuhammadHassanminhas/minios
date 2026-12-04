"use client";

import { useId, useMemo, useState } from "react";
import { BenchChart } from "@/components/charts/bench-chart";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { ErrorText } from "@/components/kit/kit";
import { api } from "@/lib/api";
import { FileTable, Reading, useFile, type FileRow } from "./Probe";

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
  const id = useId();
  return (
    <div className="flex items-center gap-1.5">
      <label htmlFor={id} className="text-xs text-muted-foreground">
        {name}
      </label>
      <NativeSelect id={id} name={name} size="sm" value={value} onChange={(event) => onChange(event.target.value)} className="font-mono text-xs">
        <NativeSelectOption value="">all</NativeSelectOption>
        {[...new Set(rows.map((row) => row[name]))].map((choice) => (
          <NativeSelectOption key={choice} value={choice}>
            {choice}
          </NativeSelectOption>
        ))}
      </NativeSelect>
    </div>
  );
}

export default function Benchmark({ active }: { active: boolean }) {
  const { data, problem } = useFile(active, api.bench);
  const [workload, setWorkload] = useState("");
  const [algo, setAlgo] = useState("");
  const rows = useMemo(
    () => (data?.rows ?? []).filter((row) => (!workload || row.workload === workload) && (!algo || row.algo === algo)),
    [data, workload, algo],
  );

  return (
    <div className="flex flex-col gap-4">
      <ErrorText text={problem} className="text-sm" />
      {data ? (
        <>
          <BenchChart summary={data.summary} />
          <FileTable
            label="Benchmark runs"
            title={`bench.csv · ${rows.length} of ${data.rows.length} rows`}
            rows={rows}
            all={data.rows}
            attributes={(row) => ({ "data-bench": `${row.workload}-${row.seed}-${row.algo}-${row.quantum || "-"}` })}
            empty="-"
            actions={
              <>
                <Filter name="workload" rows={data.rows} value={workload} onChange={setWorkload} />
                <Filter name="algo" rows={data.rows} value={algo} onChange={setAlgo} />
              </>
            }
          />
          <FileTable
            label="Benchmark summary"
            title={`summary.csv · ${data.summary.length} rows`}
            rows={data.summary}
            attributes={(row) => ({ "data-summary": `${row.workload}-${row.algo}-${row.quantum || "-"}-${row.metric}` })}
            empty="-"
          />
        </>
      ) : null}
      {!data && !problem ? <Reading /> : null}
    </div>
  );
}
