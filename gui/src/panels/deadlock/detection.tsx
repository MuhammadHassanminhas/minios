import { useState } from "react";
import { ErrorText } from "@/components/kit/kit";
import { useRun } from "@/components/kit/run";
import { api, type DetectResult } from "@/lib/api";
import { cn } from "@/lib/utils";
import WaitForGraph from "../WaitForGraph";
import { SourceForm, type Source } from "./source-form";

export function Verdict({ ok, children, ...props }: { ok: boolean; children: string } & Record<`data-${string}`, boolean>) {
  return (
    <p
      {...props}
      className={cn(
        "rounded-md border px-3 py-2 font-mono text-sm break-words",
        ok ? "border-good/40 text-good" : "border-bad/50 bg-bad/10 text-bad",
      )}
    >
      {children}
    </p>
  );
}

export function Detection() {
  const [result, setResult] = useState<DetectResult | null>(null);
  const { busy, error, run } = useRun();

  async function detect(source: Source) {
    setResult(null);
    const body = "path" in source ? source : { available: source.available, allocation: source.allocation, request: source.other };
    const reply = await run(() => api.detect(body));
    if (reply) {
      setResult(reply);
    }
  }

  return (
    <div className="flex min-w-0 flex-col gap-3">
      <SourceForm name="detect" file="workloads/detect.txt" other="request" button="Detect" busy={busy} onRun={detect} />
      <ErrorText text={error} />
      {result && (
        <>
          <Verdict ok={result.deadlocked.length === 0} data-result>
            {result.text.split("\n")[0]}
          </Verdict>
          <div className="w-fit max-w-full rounded-lg border bg-card p-3">
            <WaitForGraph nodes={result.processes} deadlocked={result.deadlocked} edges={result.wait_for.edges} />
            <p className="mt-2 font-mono text-xs text-muted-foreground">a → b: a waits for b</p>
          </div>
        </>
      )}
    </div>
  );
}
