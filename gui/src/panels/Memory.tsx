import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { api, ApiError, type MemoryMap, type PageReplacement, type Translation } from "@/lib/api";

const FIELD = "rounded border border-line bg-page px-2 py-1 font-mono text-sm";
const BUTTON = "rounded border border-line px-3 py-1";
const CELL = "min-w-8 border border-line px-2 py-1 text-center";
const ALGORITHMS = ["fifo", "lru", "opt"];

function describe(error: unknown) {
  return error instanceof ApiError ? `ERR ${error.code}: ${error.message}` : "not connected";
}

function words(text: string) {
  return text
    .split(/\s+/)
    .filter(Boolean)
    .map((word) => (/^-?\d+$/.test(word) ? Number(word) : word));
}

function number(text: string) {
  return words(text)[0] ?? "";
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

function owner(pid: number | null) {
  return pid === null ? "HOLE" : `P${pid}`;
}

function Bar({ map }: { map: MemoryMap }) {
  return (
    <div className="overflow-x-auto pb-1">
      <div className="flex min-w-xl">
        {map.regions.map((region, index) => (
          <div
            key={region.start}
            className="min-w-0"
            style={{ width: `${((region.end - region.start) / map.size_kb) * 100}%` }}
          >
            <div
              data-region={`${region.start}-${owner(region.pid)}-${region.end}`}
              title={`${owner(region.pid)}: ${region.start} to ${region.end} KB`}
              className={`overflow-hidden border border-ink py-2 text-center font-mono text-xs ${
                region.pid === null ? "border-dashed text-muted-foreground" : "bg-subtle"
              }`}
            >
              {owner(region.pid)}
            </div>
            <div className="flex justify-between font-mono text-xs text-muted-foreground">
              <span>{region.start}</span>
              {index === map.regions.length - 1 && <span>{region.end}</span>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function Contiguous({ active }: { active: boolean }) {
  const [map, setMap] = useState<MemoryMap | null>(null);
  const [problem, setProblem] = useState("");
  const [size, setSize] = useState("100");
  const [pid, setPid] = useState("1");
  const [kb, setKb] = useState("30");
  const [fit, setFit] = useState("first");

  useEffect(() => {
    if (active) {
      setProblem("");
      api.mem().then(setMap, (error) => {
        setMap(null);
        setProblem(error instanceof ApiError && error.code === "E06" ? "" : describe(error));
      });
    }
  }, [active]);

  async function apply(action: () => Promise<MemoryMap>) {
    setProblem("");
    try {
      setMap(await action());
    } catch (error) {
      setProblem(describe(error));
    }
  }

  return (
    <section className="flex flex-col gap-3">
      <h3 className="font-semibold">Contiguous allocation</h3>
      <Form name="init" onSubmit={() => apply(() => api.memInit(number(size)))}>
        <Field label="Size KB" value={size} onChange={setSize} />
        <button className={BUTTON}>Init</button>
      </Form>
      <Form name="malloc" onSubmit={() => apply(() => api.malloc(number(pid), number(kb), fit))}>
        <Field label="PID" value={pid} onChange={setPid} />
        <Field label="KB" value={kb} onChange={setKb} />
        <label className="flex items-center gap-2">
          Fit
          <select name="fit" value={fit} onChange={(event) => setFit(event.target.value)} className={FIELD}>
            <option>first</option>
            <option>best</option>
            <option>worst</option>
          </select>
        </label>
        <button className={BUTTON}>Malloc</button>
        <button type="button" name="free" className={BUTTON} onClick={() => apply(() => api.free(number(pid)))}>
          Free PID
        </button>
      </Form>
      <Problem text={problem} />
      {!map && <p className="text-sm text-muted-foreground">Memory is not initialised.</p>}
      {map && (
        <>
          <Bar map={map} />
          <ul className="font-mono text-sm">
            {map.regions.map((region, index) => (
              <li key={region.start} className="flex items-center gap-3 py-0.5">
                <span className="w-48">{map.text.split("\n")[index]}</span>
                {region.pid !== null && (
                  <button type="button" className={BUTTON} onClick={() => apply(() => api.free(region.pid!))}>
                    Free P{region.pid}
                  </button>
                )}
              </li>
            ))}
          </ul>
          <p data-metric="frag" className="font-mono text-sm">
            {map.text.split("\n").at(-1)}
          </p>
        </>
      )}
    </section>
  );
}

function Translate() {
  const [size, setSize] = useState("1024");
  const [table, setTable] = useState("5 2 7");
  const [logical, setLogical] = useState("2100");
  const [result, setResult] = useState<(Translation & { split: string }) | null>(null);
  const [problem, setProblem] = useState("");

  async function run() {
    setProblem("");
    setResult(null);
    try {
      const request = { pagesize: number(size), table: words(table), logical: number(logical) };
      const reply = await api.translate(request);
      const split = `${request.logical} = page ${reply.page} × ${request.pagesize} + offset ${reply.offset}`;
      setResult({ ...reply, split });
    } catch (error) {
      setProblem(describe(error));
    }
  }

  return (
    <section className="flex flex-col gap-3">
      <h3 className="font-semibold">Address translation</h3>
      <Form name="translate" onSubmit={run}>
        <Field label="Page size" value={size} onChange={setSize} />
        <Field label="Page table" value={table} onChange={setTable} wide />
        <Field label="Logical address" value={logical} onChange={setLogical} />
        <button className={BUTTON}>Translate</button>
      </Form>
      <Problem text={problem} />
      {result && (
        <div className="font-mono text-sm">
          <p className="text-muted-foreground">{result.split}</p>
          <p data-metric="translation">{result.text}</p>
        </div>
      )}
    </section>
  );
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
    <div className="mt-4 flex flex-col gap-8">
      <Contiguous active={active} />
      <Translate />
      <Replacement />
    </div>
  );
}
