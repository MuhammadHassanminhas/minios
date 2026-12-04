import { useState, type FormEvent, type ReactNode } from "react";
import { api, ApiError, type BankersResult, type BankerState, type DetectResult } from "@/lib/api";
import WaitForGraph from "./WaitForGraph";

const FIELD = "rounded border border-line bg-page px-2 py-1 font-mono text-sm";
const BUTTON = "rounded border border-line px-3 py-1 text-sm aria-pressed:bg-subtle aria-pressed:font-semibold";
const CELL = "border border-line px-3 py-1 text-left";

function values(line: string) {
  const words = line.split(/[\s,]+/).filter(Boolean);
  return words.map((word) => (/^\d+$/.test(word) ? Number(word) : word)) as number[];
}

function rows(text: string) {
  return text.split("\n").map(values).filter((row) => row.length > 0);
}

function message(error: unknown) {
  return error instanceof ApiError ? `ERR ${error.code}: ${error.message}` : "not connected";
}

function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="font-mono text-sm">
        <thead>
          <tr>
            {head.map((title) => (
              <th key={title} scope="col" className={CELL}>
                {title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

type Source = { path: string } | { available: number[]; allocation: number[][]; other: number[][] };

function SourceForm({ name, file, other, onRun }: { name: string; file: string; other: string; onRun: (source: Source) => void }) {
  const [mode, setMode] = useState("file");
  const [path, setPath] = useState(file);
  const [texts, setTexts] = useState({ available: "", allocation: "", other: "" });

  function submit(event: FormEvent) {
    event.preventDefault();
    onRun(
      mode === "file"
        ? { path }
        : { available: values(texts.available), allocation: rows(texts.allocation), other: rows(texts.other) },
    );
  }

  return (
    <form name={name} onSubmit={submit} className="flex flex-wrap items-end gap-3 text-sm">
      <label className="flex flex-col gap-1">
        Source
        <select name="mode" value={mode} onChange={(event) => setMode(event.target.value)} className={FIELD}>
          <option value="file">file</option>
          <option value="matrix">matrices</option>
        </select>
      </label>
      {mode === "file" ? (
        <label className="flex flex-col gap-1">
          Path
          <input name="path" value={path} onChange={(event) => setPath(event.target.value)} className={`w-72 ${FIELD}`} />
        </label>
      ) : (
        (["available", "allocation", "other"] as const).map((key) => (
          <label key={key} className="flex flex-col gap-1">
            {key === "other" ? other : key}
            <textarea
              name={key}
              rows={key === "available" ? 1 : 5}
              value={texts[key]}
              onChange={(event) => setTexts({ ...texts, [key]: event.target.value })}
              className={`w-40 ${FIELD}`}
            />
          </label>
        ))
      )}
      <button type="submit" className={BUTTON}>
        {name === "banker" ? "Check safety" : "Detect"}
      </button>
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

function Safety({ result }: { result: BankersResult }) {
  const sequence = result.sequence.map((pid) => `P${pid}`).join(",");

  return (
    <>
      <Table head={["Process", "NEED"]}>
        {result.need.map((row, pid) => (
          <tr key={pid}>
            <th scope="row" className={CELL}>{`P${pid}`}</th>
            <td data-need={pid} className={CELL}>
              {row.join(" ")}
            </td>
          </tr>
        ))}
      </Table>
      <p data-safe className={`font-mono text-sm ${result.safe ? "text-good" : "text-bad"}`}>
        {result.safe ? `SAFE: <${sequence}>` : "UNSAFE"}
      </p>
      <p className="text-sm">
        Safe sequence: <span className="font-mono">{result.safe ? sequence : "none"}</span>
      </p>
      <Table head={["pid", "need", "work_before", "work_after"]}>
        {result.steps.map((step, index) => (
          <tr key={step.pid} data-step={index}>
            <td className={CELL}>{`P${step.pid}`}</td>
            <td className={CELL}>{step.need.join(" ")}</td>
            <td className={CELL}>{step.work_before.join(" ")}</td>
            <td className={CELL}>{step.work_after.join(" ")}</td>
          </tr>
        ))}
      </Table>
    </>
  );
}

function Banker() {
  const [result, setResult] = useState<BankersResult | null>(null);
  const [reply, setReply] = useState<{ verdict: string; state: BankerState } | null>(null);
  const [problem, setProblem] = useState("");
  const [pid, setPid] = useState("");
  const [vector, setVector] = useState("");

  async function load(source: Source) {
    setResult(null);
    setReply(null);
    setProblem("");
    try {
      const body = "path" in source ? source : { available: source.available, allocation: source.allocation, max: source.other };
      setResult(await api.bankers(body));
    } catch (error) {
      setProblem(message(error));
    }
  }

  async function ask(event: FormEvent) {
    event.preventDefault();
    setReply(null);
    setProblem("");
    try {
      setReply(await api.request(values(pid)[0] ?? "", values(vector)));
    } catch (error) {
      setProblem(message(error));
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <SourceForm name="banker" file="workloads/bankers.txt" other="max" onRun={load} />
      {result && <Safety result={result} />}
      <form name="request" onSubmit={ask} className="flex flex-wrap items-end gap-3 text-sm">
        <label className="flex flex-col gap-1">
          Request by pid
          <input name="pid" value={pid} onChange={(event) => setPid(event.target.value)} className={`w-20 ${FIELD}`} />
        </label>
        <label className="flex flex-col gap-1">
          Vector
          <input name="vector" value={vector} onChange={(event) => setVector(event.target.value)} className={`w-40 ${FIELD}`} />
        </label>
        <button type="submit" className={BUTTON}>
          Request
        </button>
      </form>
      <Problem text={problem} />
      {reply && (
        <>
          <p data-verdict className={`font-mono text-sm ${reply.verdict === "GRANTED" ? "text-good" : "text-bad"}`}>
            {reply.verdict}
          </p>
          <p data-available className="font-mono text-sm">{`available ${reply.state.available.join(" ")}`}</p>
          <Table head={["Process", "allocation", "need"]}>
            {reply.state.allocation.map((row, index) => (
              <tr key={index}>
                <th scope="row" className={CELL}>{`P${index}`}</th>
                <td data-allocation={index} className={CELL}>
                  {row.join(" ")}
                </td>
                <td data-new-need={index} className={CELL}>
                  {reply.state.need[index].join(" ")}
                </td>
              </tr>
            ))}
          </Table>
        </>
      )}
    </div>
  );
}

function Detection() {
  const [result, setResult] = useState<DetectResult | null>(null);
  const [problem, setProblem] = useState("");

  async function run(source: Source) {
    setResult(null);
    setProblem("");
    try {
      const body = "path" in source ? source : { available: source.available, allocation: source.allocation, request: source.other };
      setResult(await api.detect(body));
    } catch (error) {
      setProblem(message(error));
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <SourceForm name="detect" file="workloads/detect.txt" other="request" onRun={run} />
      <Problem text={problem} />
      {result && (
        <>
          <p data-result className={`font-mono text-sm ${result.deadlocked.length ? "text-bad" : "text-good"}`}>
            {result.text.split("\n")[0]}
          </p>
          <WaitForGraph nodes={result.processes} deadlocked={result.deadlocked} edges={result.wait_for.edges} />
          {result.deadlocked.length > 0 && (
            <p className="text-sm text-muted-foreground">Arrow a to b: a waits for b. Thick red circles are deadlocked.</p>
          )}
        </>
      )}
    </div>
  );
}

export default function Deadlock() {
  const [tab, setTab] = useState("banker");

  return (
    <div className="mt-4 flex flex-col gap-4">
      <div className="flex gap-2">
        {[
          ["banker", "Banker"],
          ["detection", "Detection"],
        ].map(([id, title]) => (
          <button key={id} type="button" data-tab={id} aria-pressed={tab === id} onClick={() => setTab(id)} className={BUTTON}>
            {title}
          </button>
        ))}
      </div>
      <div hidden={tab !== "banker"}>
        <Banker />
      </div>
      <div hidden={tab !== "detection"}>
        <Detection />
      </div>
    </div>
  );
}
