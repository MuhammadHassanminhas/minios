import { useCallback, useId, useRef, useState, type FormEvent } from "react";
import { DataTable, type DataColumn } from "@/components/data-table/data-table";
import { ErrorText, Field, RunButton } from "@/components/kit/kit";
import { useRun } from "@/components/kit/run";
import { Input } from "@/components/ui/input";
import { api, type BankersResult, type BankerState, type SafetyStep } from "@/lib/api";
import { pidColor } from "@/lib/colors";
import { Verdict } from "./detection";
import { SourceForm, values, type Source } from "./source-form";
import { Stepper } from "./stepper";

interface Row {
  pid: number;
  allocation: string;
  max: string;
  need: string;
}

const join = (row: number[] | undefined) => row?.join(" ") ?? "";

function vector(id: keyof Row, header: string, hook?: string): DataColumn<Row> {
  return {
    id,
    header,
    numeric: true,
    sortable: false,
    accessor: (row) => row[id],
    cellProps: hook ? (row) => ({ [`data-${hook}`]: row.pid }) : undefined,
  };
}

const PROCESS: DataColumn<Row> = {
  id: "pid",
  header: "Process",
  accessor: (row) => `P${row.pid}`,
  cell: (row, text) => (
    <span className="flex items-center gap-2 font-mono">
      <span aria-hidden className="size-2.5 rounded-sm" style={{ background: pidColor(row.pid) }} />
      {text}
    </span>
  ),
};

const STATE_COLUMNS = [PROCESS, vector("allocation", "Allocation"), vector("max", "Max"), vector("need", "Need", "need")];
const REPLY_COLUMNS = [PROCESS, vector("allocation", "Allocation", "allocation"), vector("need", "Need", "new-need")];

const STEP_COLUMNS: DataColumn<SafetyStep>[] = [
  { id: "pid", header: "Process", accessor: (step) => `P${step.pid}`, sortable: false },
  { id: "need", header: "Need", numeric: true, sortable: false, accessor: (step) => join(step.need) },
  { id: "before", header: "Work before", numeric: true, sortable: false, accessor: (step) => join(step.work_before) },
  { id: "after", header: "Work after", numeric: true, sortable: false, accessor: (step) => join(step.work_after) },
];

function stateRows(need: number[][], state: BankerState | null): Row[] {
  return need.map((row, pid) => ({
    pid,
    allocation: join(state?.allocation[pid]),
    max: join(state?.max[pid]),
    need: join(row),
  }));
}

const BOX = "flex flex-wrap items-end gap-2 rounded-lg border bg-card p-3";

export function Banker() {
  const id = useId();
  const [result, setResult] = useState<BankersResult | null>(null);
  const [state, setState] = useState<BankerState | null>(null);
  const [reply, setReply] = useState<{ verdict: string; state: BankerState } | null>(null);
  const [pid, setPid] = useState("");
  const [vec, setVec] = useState("");
  const [doing, setDoing] = useState("");
  const [at, setAt] = useState(-1);
  const loads = useRef(0);
  const { busy, error, run } = useRun();
  const move = useCallback((next: (now: number) => number) => setAt(next), []);

  async function load(source: Source) {
    const mine = ++loads.current;
    setDoing("banker");
    setResult(null);
    setState(null);
    setReply(null);
    setAt(-1);
    const body = "path" in source ? source : { available: source.available, allocation: source.allocation, max: source.other };
    const loaded = await run(() => api.bankers(body));
    if (!loaded) {
      return;
    }
    setResult(loaded);
    const zero = loaded.need[0]?.map(() => 0);
    const snapshot = zero ? await api.request(0, zero).catch(() => null) : null;
    if (snapshot && loads.current === mine) {
      setState(snapshot.state);
    }
  }

  async function ask(event: FormEvent) {
    event.preventDefault();
    setDoing("request");
    setReply(null);
    const answer = await run(() => api.request(values(pid)[0] ?? "", values(vec)));
    if (answer) {
      setReply(answer);
    }
  }

  const order = result?.safe ? result.sequence : [];
  const available = state?.available ?? result?.steps[0]?.work_before;

  return (
    <div className="grid min-w-0 items-start gap-3 xl:grid-cols-2">
      <SourceForm name="banker" file="workloads/bankers.txt" other="max" button="Check safety" busy={busy && doing === "banker"} onRun={load} />
      <form name="request" onSubmit={ask} className={BOX}>
        <Field label="PID" htmlFor={`${id}-pid`} className="w-20">
          <Input id={`${id}-pid`} name="pid" value={pid} onChange={(event) => setPid(event.target.value)} className="h-8 font-mono" />
        </Field>
        <Field label="Request" htmlFor={`${id}-vector`} className="w-36">
          <Input id={`${id}-vector`} name="vector" value={vec} onChange={(event) => setVec(event.target.value)} className="h-8 font-mono" />
        </Field>
        <RunButton type="submit" busy={busy && doing === "request"} shortcut="Enter">
          Request
        </RunButton>
      </form>
      <ErrorText text={error} className="xl:col-span-2" />
      {result && (
        <div className="flex min-w-0 flex-col gap-2 xl:col-span-2">
          <Verdict ok={result.safe} data-safe>
            {result.safe ? `SAFE: <${order.map((p) => `P${p}`).join(",")}>` : "UNSAFE"}
          </Verdict>
          {order.length ? <Stepper order={order} at={at} work={result.steps[at]?.work_after} onMove={move} /> : null}
        </div>
      )}
      {result && (
        <DataTable
          label="Banker state"
          title="State"
          columns={STATE_COLUMNS}
          data={stateRows(result.need, state)}
          rowId={(row) => String(row.pid)}
          rowProps={(row) => (order.indexOf(row.pid) > -1 && order.indexOf(row.pid) < at ? { className: "text-muted-foreground" } : {})}
          highlightedId={at >= 0 ? String(order[at]) : null}
          summaryRows={available ? [{ id: "available", cells: { pid: "Available", need: join(available) } }] : []}
        />
      )}
      {result && (
        <DataTable
          label="Safety steps"
          title="Steps"
          columns={STEP_COLUMNS}
          data={result.steps}
          rowId={(_, index) => String(index)}
          rowProps={(step) => ({ "data-step": result.steps.indexOf(step) })}
          highlightedId={at >= 0 ? String(at) : null}
          empty="No steps"
        />
      )}
      {reply && (
        <div className="flex min-w-0 flex-col gap-2 xl:col-span-2">
          <Verdict ok={reply.verdict === "GRANTED"} data-verdict>
            {reply.verdict}
          </Verdict>
          <p data-available className="font-mono text-sm tabular-nums">{`available ${reply.state.available.join(" ")}`}</p>
          <DataTable
            label="After request"
            title="After request"
            columns={REPLY_COLUMNS}
            data={stateRows(reply.state.need, reply.state)}
            rowId={(row) => String(row.pid)}
          />
        </div>
      )}
    </div>
  );
}
