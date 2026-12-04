import { useEffect, useState } from "react";
import { Pause, Play, RotateCcw, StepForward } from "lucide-react";
import { Button } from "@/components/ui/button";
import { pidColor, pidTextColor } from "@/lib/colors";
import { cn } from "@/lib/utils";

const TICK_MS = 700;

function useReducedMotion() {
  const [still, setStill] = useState(true);
  useEffect(() => {
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setStill(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return still;
}

interface StepperProps {
  order: number[];
  at: number;
  work: number[] | undefined;
  onMove: (next: (at: number) => number) => void;
}

export function Stepper({ order, at, work, onMove }: StepperProps) {
  const still = useReducedMotion();
  const [playing, setPlaying] = useState(false);
  const last = order.length - 1;
  const running = playing && !still && at < last;

  useEffect(() => {
    if (!running) {
      return;
    }
    const timer = window.setInterval(() => onMove((now) => Math.min(now + 1, last)), TICK_MS);
    return () => window.clearInterval(timer);
  }, [running, last, onMove]);

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button type="button" size="sm" variant="outline" disabled={at >= last} onClick={() => onMove((now) => Math.min(now + 1, last))}>
        <StepForward />
        Step
      </Button>
      {still ? null : (
        <Button
          type="button"
          size="sm"
          variant="outline"
          disabled={at >= last}
          aria-pressed={running}
          onClick={() => setPlaying(!running)}
        >
          {running ? <Pause /> : <Play />}
          {running ? "Pause" : "Play"}
        </Button>
      )}
      <Button
        type="button"
        size="sm"
        variant="ghost"
        disabled={at < 0}
        onClick={() => {
          setPlaying(false);
          onMove(() => -1);
        }}
      >
        <RotateCcw />
        Reset
      </Button>
      <ol aria-label="Safe order" className="flex flex-wrap items-center gap-1 font-mono text-xs">
        {order.map((pid, index) => (
          <li
            key={pid}
            aria-current={index === at ? "step" : undefined}
            className={cn(
              "rounded-md border px-1.5 py-0.5 tabular-nums transition-colors duration-150 ease-out",
              index > at && "text-muted-foreground",
            )}
            style={index <= at ? { background: pidColor(pid), color: pidTextColor(pid), borderColor: pidColor(pid) } : undefined}
          >
            {`P${pid}`}
          </li>
        ))}
      </ol>
      <span className="font-mono text-xs text-muted-foreground tabular-nums" aria-live="polite">
        {at < 0 ? `0/${order.length}` : `${at + 1}/${order.length} · work ${work?.join(" ") ?? ""}`}
      </span>
    </div>
  );
}
