"use client";

import { useState, type FormEvent, type ReactNode } from "react";
import { api, ApiError, type PageReplacement } from "@/lib/api";
import Contiguous from "./memory/Contiguous";
import Translate from "./memory/Translate";
import { number, words } from "./memory/parse";

const FIELD = "rounded border border-line bg-page px-2 py-1 font-mono text-sm";
const BUTTON = "rounded border border-line px-3 py-1";
const CELL = "min-w-8 border border-line px-2 py-1 text-center";
const ALGORITHMS = ["fifo", "lru", "opt"];

function describe(error: unknown) {
  return error instanceof ApiError ? `ERR ${error.code}: ${error.message}` : "not connected";
}

function Field(props: { label: string; value: string; onChange: (value: string) => void; wide?: boolean }) {
  return (
    <label className="flex items-center gap-2">
      {props.label}
      <input
        name={props.label.toLowerCase().replaceAll(" ", "-")}
        value={props.value}
        onChange={(event) => props.onChange(event.target.value)}
        className={`${props.wide ? "w-80 max-w-full" : "w-24"} ${FIELD}`}
      />
    </label>
  );
}

function Form({ name, onSubmit, children }: { name: string; onSubmit: () => void; children: ReactNode }) {
  function submit(event: FormEvent) {
    event.preventDefault();
    onSubmit();
  }

  return (
    <form name={name} onSubmit={submit} className="flex flex-wrap items-center gap-3 text-sm">
      {children}
    </form>
  );
}

function Problem({ text }: { text: string }) {
  return text ? (
    <p role="alert" className="font-mono text-sm text-bad">
      {text}
    </p>
  ) : null;
}

function Grid({ result, refs }: { result: PageReplacement["results"][number]; refs: (number | string)[] }) {
  const columns = result.frames_over_time;
  const faults = refs.map((page, step) => step === 0 || !columns[step - 1].includes(Number(page)));

  return (
    <div>
      <p className="text-sm">
        {result.algo.toUpperCase()} faults: <span data-metric={`${result.algo}-faults`}>{result.faults}</span>
      </p>
      <div className="overflow-x-auto">
        <table className="font-mono text-sm">
          <thead>
            <tr>
              {refs.map((page, step) => (
                <th key={step} data-fault={faults[step] ? "1" : undefined} className={`${CELL} ${faults[step] ? "text-bad" : ""}`}>
                  {page}
                  <span className="block text-xs font-normal">{faults[step] ? "F" : " "}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {columns[0].map((_, slot) => (
              <tr key={slot}>
                {columns.map((column, step) => (
                  <td key={step} data-cell={`${result.algo}-${step}-${slot}`} className={`${CELL} ${faults[step] ? "bg-subtle" : ""}`}>
                    {column[slot]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Replacement() {
  const [frames, setFrames] = useState("3");
  const [text, setText] = useState("7 0 1 2 0 3 0 4 2 3 0 3 2 1 2 0 1 7 0 1");
  const [chosen, setChosen] = useState(ALGORITHMS);
  const [run, setRun] = useState<{ refs: (number | string)[]; results: PageReplacement["results"] } | null>(null);
  const [problem, setProblem] = useState("");

  async function submit() {
    setProblem("");
    setRun(null);
    try {
      const refs = words(text);
      const algos = ALGORITHMS.filter((algo) => chosen.includes(algo));
      const { results } = await api.pagerep({ algos, frames: number(frames), refs });
      setRun({ refs, results });
    } catch (error) {
      setProblem(describe(error));
    }
  }

  return (
    <section className="flex flex-col gap-3">
      <h3 className="font-semibold">Page replacement</h3>
      <Form name="pagerep" onSubmit={submit}>
        <Field label="Frames" value={frames} onChange={setFrames} />
        <Field label="References" value={text} onChange={setText} wide />
        {ALGORITHMS.map((algo) => (
          <label key={algo} className="flex items-center gap-1">
            <input
              type="checkbox"
              name={algo}
              checked={chosen.includes(algo)}
              onChange={() =>
                setChosen((old) => (old.includes(algo) ? old.filter((name) => name !== algo) : [...old, algo]))
              }
            />
            {algo}
          </label>
        ))}
        <button className={BUTTON}>Run</button>
      </Form>
      <Problem text={problem} />
      {run?.results.map((result) => <Grid key={result.algo} result={result} refs={run.refs} />)}
    </section>
  );
}

export default function Memory({ active }: { active: boolean }) {
  return (
    <div className="flex flex-col gap-4">
      <div className="grid items-start gap-4 2xl:grid-cols-2">
        <Contiguous active={active} />
        <Translate />
      </div>
      <Replacement />
    </div>
  );
}
