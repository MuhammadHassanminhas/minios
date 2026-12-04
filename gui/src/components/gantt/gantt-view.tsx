"use client";

import { useCallback, useId, useState } from "react";
import { ZoomOut } from "lucide-react";
import { Section } from "@/components/kit/kit";
import { Button } from "@/components/ui/button";
import { Toggle } from "@/components/ui/toggle";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { GanttChart } from "./gantt-chart";
import { useReducedMotion } from "./hooks";
import type { GanttMode, Segment } from "./option";
import { ReplayBar, useReplay } from "./replay";
import { SegmentTable } from "./segment-table";

export interface GanttRun {
  id: string;
  label: string;
  segments: Segment[];
}

interface GanttViewProps {
  runs: GanttRun[];
  title?: string;
  mark?: boolean;
  mode?: GanttMode;
  highlight?: number | null;
  onHover?: (pid: number | null) => void;
}

export function GanttView({ runs, title = "Gantt", mark, mode: first = "lanes", highlight, onHover }: GanttViewProps) {
  const group = useId();
  const [mode, setMode] = useState<GanttMode>(first);
  const [data, setData] = useState(false);
  const [zoomKey, setZoomKey] = useState(0);
  const [hover, setHover] = useState<number | null>(null);
  const lit = highlight === undefined ? hover : highlight;
  const max = Math.max(0, ...runs.map((run) => run.segments.at(-1)?.end ?? 0));
  const many = runs.length > 1;
  const reduced = useReducedMotion();
  const replay = useReplay(max, reduced);
  const until = replay.t < max ? replay.t : null;
  const hovered = useCallback(
    (pid: number | null) => {
      setHover(pid);
      onHover?.(pid);
    },
    [onHover],
  );

  const actions = (
    <>
      <ToggleGroup
        type="single"
        variant="outline"
        size="sm"
        value={mode}
        onValueChange={(value) => value && setMode(value as GanttMode)}
        aria-label="Gantt view"
      >
        <ToggleGroupItem value="lanes">Lanes</ToggleGroupItem>
        <ToggleGroupItem value="cpu">CPU</ToggleGroupItem>
      </ToggleGroup>
      <Toggle variant="outline" size="sm" pressed={data} onPressedChange={setData}>
        Data
      </Toggle>
      <Tooltip>
        <TooltipTrigger asChild>
          <Button variant="outline" size="icon-sm" aria-label="Reset zoom" onClick={() => setZoomKey((key) => key + 1)}>
            <ZoomOut />
          </Button>
        </TooltipTrigger>
        <TooltipContent>Reset zoom</TooltipContent>
      </Tooltip>
    </>
  );

  return (
    <Section title={title} actions={actions}>
      <div className="grid gap-3">
        <ReplayBar replay={replay} reduced={reduced} />
        {runs.map((run, index) => (
          <div key={run.id} className="grid min-w-0 gap-2">
            {many ? <h3 className="font-mono text-xs text-muted-foreground">{run.label}</h3> : null}
            <GanttChart
              segments={run.segments}
              mode={mode}
              label={`Gantt chart ${run.label}`}
              max={max}
              until={until}
              highlight={lit}
              onHover={hovered}
              group={many ? group : undefined}
              zoomKey={zoomKey}
              slider={index === runs.length - 1}
            />
            <SegmentTable
              segments={run.segments}
              label={`${run.label} segments`}
              hidden={!data}
              mark={mark}
              highlight={lit}
              onHover={hovered}
            />
          </div>
        ))}
      </div>
    </Section>
  );
}
