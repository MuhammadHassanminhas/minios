export interface Pcb {
  pid: number;
  name: string;
  state: "NEW" | "READY" | "RUNNING" | "WAITING" | "TERMINATED";
  arrival: number;
  burst: number;
  remaining: number;
  priority: number;
  first_run: number | null;
  finish: number | null;
  parent: number | null;
}

export interface Transition {
  tick: number | null;
  pid: number;
  from: string | null;
  to: string;
  reason: string;
}

export interface ScheduleResult {
  algo: string;
  quantum: number | null;
  gantt: { start: number; end: number; pid: number | null; name: string }[];
  rows: { pid: number; name: string; ct: number; tat: number; wt: number; rt: number }[];
  avg_wt: number;
  avg_tat: number;
  avg_rt: number;
  cpu_util: number;
  throughput: number;
  switches: number;
  max_wt: number;
  text: string;
  trace: {
    t: number;
    running: number | null;
    ready: number[];
    events: { pid: number; from: string; to: string }[];
    reason: string;
  }[];
  queues?: number[][];
}

export interface SchedRequest {
  algo: string;
  quantum?: number | string | null;
  preempt?: boolean;
  aging?: boolean;
}

export interface AdviceRow {
  algo: string;
  quantum: number | null;
  avg_wt: number;
  avg_tat: number;
  avg_rt: number;
  switches: number;
  max_wt: number;
  dropped: string | null;
}

export interface Advice {
  profile: {
    jobs: number;
    mean_burst: number;
    std_burst: number;
    short_share: number;
    mean_gap: number;
    all_at_once: boolean;
  };
  class: string;
  metric: string;
  rows: AdviceRow[];
  recommend: AdviceRow | null;
  runner_up: AdviceRow | null;
  trade_off: string;
  starvation: string[];
  text: string;
}

export type FileOrText = { path: string } | { csv: string };

export interface BankerState {
  available: number[];
  allocation: number[][];
  max: number[][];
  need: number[][];
}

export interface SafetyStep {
  pid: number;
  need: number[];
  work_before: number[];
  work_after: number[];
}

export interface BankersResult {
  need: number[][];
  safe: boolean;
  sequence: number[];
  steps: SafetyStep[];
  state: BankerState;
}

export type BankersRequest = { path: string } | Omit<BankerState, "need">;

export type DetectRequest =
  | { path: string }
  | { available: number[]; allocation: number[][]; request: number[][] };

export interface DetectResult {
  deadlocked: number[];
  wait_for: { edges: [number, number][] };
  order: number[];
  processes: number;
  text: string;
}

export interface MemoryMap {
  size_kb: number;
  regions: { start: number; end: number; pid: number | null }[];
  external_frag_kb: number;
  largest_hole_kb: number;
  text: string;
}

export interface Translation {
  valid: boolean;
  page: number;
  offset: number;
  frame: number | null;
  physical: number | null;
  text: string;
}

export interface PageReplacement {
  results: { algo: string; faults: number; frames_over_time: (number | null)[][] }[];
}

export interface SyncEvent {
  t_ms: number;
  thread: string;
  kind: string;
  detail: string;
  line: string;
}

export interface SyncSummary {
  problem: string;
  text: string;
}

export class ApiError extends Error {
  constructor(
    public code: string,
    message: string,
  ) {
    super(message);
  }
}

async function call<T>(path: string, body?: object): Promise<T> {
  const options = body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : undefined;
  const reply = await fetch(`/api/${path}`, options);
  const data = await reply.json();
  if (!reply.ok) {
    throw new ApiError(data.error.code, data.error.message);
  }
  return data as T;
}

export const api = {
  health: () => call<{ ok: boolean; python: string }>("health"),
  processes: () => call<{ processes: Pcb[] }>("processes"),
  load: (source: FileOrText) => call<{ processes: Pcb[] }>("load", source),
  spawn: (proc: { name: string; arrival: number | string; burst: number | string; priority: number | string }) =>
    call<{ process: Pcb }>("spawn", proc),
  kill: (pid: number | string) => call<{ process: Pcb }>("kill", { pid }),
  reset: () => call<{ ok: boolean }>("reset", {}),
  log: () => call<{ transitions: Transition[] }>("log"),
  sched: (request: SchedRequest) => call<ScheduleResult>("sched", request),
  compare: (quanta?: number[]) => call<{ results: ScheduleResult[] }>("sched/compare", { quanta }),
  advise: (source: FileOrText) => call<Advice>("advise", source),
  syncStart: (problem: string, options: { threads?: string | null; seconds?: string | null; deadlock?: boolean }) =>
    call<{ run_id: string }>(`sync/${problem}`, options),
  syncStream: (runId: string) => new EventSource(`/api/sync/stream/${encodeURIComponent(runId)}`),
  bankers: (source: BankersRequest) => call<BankersResult>("bankers", source),
  request: (pid: number, request: number[]) =>
    call<{ verdict: string; state: BankerState }>("request", { pid, request }),
  detect: (source: DetectRequest) => call<DetectResult>("detect", source),
  mem: () => call<MemoryMap>("mem"),
  memInit: (kb: number | string) => call<MemoryMap>("mem/init", { kb }),
  malloc: (pid: number | string, kb: number | string, fit: string) => call<MemoryMap>("malloc", { pid, kb, fit }),
  free: (pid: number | string) => call<MemoryMap>("free", { pid }),
  translate: (request: { pagesize: number | string; table: (number | string)[]; pid?: number; logical: number | string }) =>
    call<Translation>("translate", request),
  pagerep: (request: { algos: string[]; frames: number | string; refs: (number | string)[] }) =>
    call<PageReplacement>("pagerep", request),
  probe: () => call<{ rows: Record<string, string>[]; system: string }>("probe"),
  bench: () => call<{ rows: Record<string, string>[]; summary: Record<string, string>[] }>("bench"),
  shell: (line: string) => call<{ output: string }>("shell", { line }),
};
