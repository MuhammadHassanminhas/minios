export type PanelId =
  | "terminal"
  | "scheduler"
  | "advisor"
  | "overview"
  | "sync"
  | "deadlock"
  | "memory"
  | "probe"
  | "benchmark";

export type PanelGroup = "Run" | "Kernel" | "Data";

export interface Panel {
  id: PanelId;
  title: string;
  group: PanelGroup;
  blurb: string;
}

export const GROUPS: PanelGroup[] = ["Run", "Kernel", "Data"];

export const PANELS: Panel[] = [
  { id: "terminal", title: "Terminal", group: "Run", blurb: "The MiniOS shell" },
  { id: "scheduler", title: "Scheduler", group: "Run", blurb: "Run one CPU scheduling algorithm" },
  { id: "advisor", title: "Advisor", group: "Run", blurb: "Best algorithm for this workload" },
  { id: "overview", title: "Overview", group: "Kernel", blurb: "Process table and state changes" },
  { id: "sync", title: "Sync Lab", group: "Kernel", blurb: "Classic synchronization problems, live" },
  { id: "deadlock", title: "Deadlock", group: "Kernel", blurb: "Banker's algorithm and wait-for graph" },
  { id: "memory", title: "Memory", group: "Kernel", blurb: "Allocation, paging and page replacement" },
  { id: "probe", title: "Probe", group: "Data", blurb: "Linux process experiment results" },
  { id: "benchmark", title: "Benchmark", group: "Data", blurb: "Scheduler benchmark results" },
];

export function panelFromHash(hash: string) {
  return PANELS.find((panel) => `#${panel.id}` === hash) ?? PANELS[0];
}
