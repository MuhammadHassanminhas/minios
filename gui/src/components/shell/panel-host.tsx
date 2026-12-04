"use client";

import Advisor from "@/panels/Advisor";
import Benchmark from "@/panels/Benchmark";
import Deadlock from "@/panels/Deadlock";
import Memory from "@/panels/Memory";
import Overview from "@/panels/Overview";
import Probe from "@/panels/Probe";
import Scheduler from "@/panels/Scheduler";
import SyncLab from "@/panels/SyncLab";
import Terminal from "@/panels/Terminal";
import type { PanelId } from "@/lib/panels";

export function PanelHost({ current }: { current: PanelId }) {
  return (
    <>
      <div hidden={current !== "terminal"}>
        <Terminal active={current === "terminal"} />
      </div>
      <div hidden={current !== "scheduler"}>
        <Scheduler />
      </div>
      <div hidden={current !== "advisor"}>
        <Advisor />
      </div>
      <div hidden={current !== "overview"}>
        <Overview active={current === "overview"} />
      </div>
      <div hidden={current !== "sync"}>
        <SyncLab active={current === "sync"} />
      </div>
      <div hidden={current !== "deadlock"}>
        <Deadlock />
      </div>
      <div hidden={current !== "memory"}>
        <Memory active={current === "memory"} />
      </div>
      <div hidden={current !== "probe"}>
        <Probe active={current === "probe"} />
      </div>
      <div hidden={current !== "benchmark"}>
        <Benchmark active={current === "benchmark"} />
      </div>
    </>
  );
}
