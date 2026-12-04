"use client";

import { useEffect, useState } from "react";
import { Pause, Play, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";

const SPEEDS = ["0.5", "1", "2"];
const FRAME_MS = 200;

export function useReplay(end: number, reduced: boolean) {
  const [t, setT] = useState(end);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState("1");
  const live = playing && !reduced && t < end;

  useEffect(() => {
    if (!live) {
      return;
    }
    const chunk = Math.max(1, Math.ceil(end / 100));
    const timer = setInterval(() => setT((now) => Math.min(end, now + chunk)), FRAME_MS / Number(speed));
    return () => clearInterval(timer);
  }, [live, speed, end]);

  return {
    t,
    end,
    playing: live,
    speed,
    setSpeed,
    play: () => {
      if (t >= end) {
        setT(0);
      }
      setPlaying(true);
    },
    pause: () => setPlaying(false),
    step: (delta: number) => {
      setPlaying(false);
      setT((now) => Math.max(0, Math.min(end, now + delta)));
    },
    reset: () => {
      setPlaying(false);
      setT(0);
    },
  };
}

export type Replay = ReturnType<typeof useReplay>;

export function ReplayBar({ replay, reduced }: { replay: Replay; reduced: boolean }) {
  const { t, end, playing } = replay;
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {reduced ? null : (
        <Button
          variant="outline"
          size="icon-sm"
          aria-label={playing ? "Pause" : "Play"}
          onClick={playing ? replay.pause : replay.play}
        >
          {playing ? <Pause /> : <Play />}
        </Button>
      )}
      <Button variant="outline" size="sm" aria-label="Step −1 tick" disabled={t <= 0} onClick={() => replay.step(-1)}>
        −1
      </Button>
      <Button variant="outline" size="sm" aria-label="Step +1 tick" disabled={t >= end} onClick={() => replay.step(1)}>
        +1
      </Button>
      <Button variant="outline" size="icon-sm" aria-label="Reset replay" onClick={replay.reset}>
        <RotateCcw />
      </Button>
      <span className="px-1 font-mono text-xs tabular-nums" aria-live={playing ? "off" : "polite"} data-replay>
        tick {t} / {end}
      </span>
      {reduced ? null : (
        <ToggleGroup
          type="single"
          variant="outline"
          size="sm"
          value={replay.speed}
          onValueChange={(value) => value && replay.setSpeed(value)}
          aria-label="Replay speed"
          className="ml-auto"
        >
          {SPEEDS.map((speed) => (
            <ToggleGroupItem key={speed} value={speed} className="font-mono text-xs">
              {speed}×
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
      )}
    </div>
  );
}
