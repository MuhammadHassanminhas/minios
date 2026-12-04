"use client";

import { useId, useMemo, useState } from "react";
import { cn } from "@/lib/utils";

const SIZE = 320;
const RADIUS = 18;

type Point = { x: number; y: number };

function place(index: number, total: number): Point {
  const angle = (2 * Math.PI * index) / total - Math.PI / 2;
  return { x: SIZE / 2 + 120 * Math.cos(angle), y: SIZE / 2 + 120 * Math.sin(angle) };
}

function arrow(from: Point, to: Point) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const length = Math.hypot(dx, dy);
  const bend = { x: (from.x + to.x) / 2 + (-dy / length) * 22, y: (from.y + to.y) / 2 + (dx / length) * 22 };
  const trim = (point: Point, gap: number) => {
    const distance = Math.hypot(bend.x - point.x, bend.y - point.y);
    return `${point.x + ((bend.x - point.x) / distance) * gap} ${point.y + ((bend.y - point.y) / distance) * gap}`;
  };
  return `M ${trim(from, RADIUS)} Q ${bend.x} ${bend.y} ${trim(to, RADIUS + 2)}`;
}

function reaches(edges: [number, number][], start: number, goal: number) {
  const seen = new Set([start]);
  const todo = [start];
  while (todo.length) {
    const node = todo.pop()!;
    if (node === goal) {
      return true;
    }
    for (const [from, to] of edges) {
      if (from === node && !seen.has(to)) {
        seen.add(to);
        todo.push(to);
      }
    }
  }
  return false;
}

interface Props {
  nodes: number;
  deadlocked: number[];
  edges: [number, number][];
}

export default function WaitForGraph({ nodes, deadlocked, edges }: Props) {
  const [hover, setHover] = useState<number | null>(null);
  const marker = `wait-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const points = Array.from({ length: nodes }, (_, pid) => place(pid, nodes));
  const cycle = useMemo(() => edges.map(([from, to]) => reaches(edges, to, from)), [edges]);

  return (
    <div className="flex flex-col gap-2">
      <svg
        viewBox={`0 0 ${SIZE} ${SIZE}`}
        role="img"
        aria-label="Wait-for graph"
        className="w-full max-w-md"
        onMouseLeave={() => setHover(null)}
      >
        <defs>
          <marker id={`${marker}-a`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
            <path d="M0 0L10 5L0 10z" className="fill-muted-foreground" />
          </marker>
          <marker id={`${marker}-c`} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto">
            <path d="M0 0L10 5L0 10z" className="fill-bad" />
          </marker>
        </defs>
        {edges.map(([from, to], index) => {
          const near = hover === null || hover === from || hover === to;
          return (
            <path
              key={`${from}->${to}`}
              data-edge={`${from}->${to}`}
              data-cycle={cycle[index] || undefined}
              d={arrow(points[from], points[to])}
              markerEnd={`url(#${marker}-${cycle[index] ? "c" : "a"})`}
              strokeWidth={cycle[index] ? 2.5 : 1.25}
              strokeDasharray={cycle[index] ? "6 3" : undefined}
              className={cn(
                "fill-none transition-opacity duration-150 ease-out",
                cycle[index] ? "stroke-bad" : "stroke-muted-foreground",
                near ? "opacity-100" : "opacity-15",
              )}
            />
          );
        })}
        {points.map((point, pid) => {
          const stuck = deadlocked.includes(pid);
          return (
            <g
              key={pid}
              data-node={pid}
              data-deadlocked={stuck}
              onMouseEnter={() => setHover(pid)}
            >
              <circle
                cx={point.x}
                cy={point.y}
                r={RADIUS}
                strokeWidth={stuck ? 3 : 1.25}
                className={cn(
                  stuck ? "stroke-bad" : "stroke-foreground",
                  hover === pid ? "fill-muted" : "fill-card",
                )}
              />
              <text x={point.x} y={point.y + 4} textAnchor="middle" className="fill-foreground font-mono text-xs">
                P{pid}
              </text>
            </g>
          );
        })}
      </svg>
      {edges.length > 0 && (
        <ul className="flex flex-wrap gap-4 text-xs text-muted-foreground">
          {cycle.some((on) => !on) && (
            <li className="flex items-center gap-1.5">
              <svg width="24" height="8" aria-hidden>
                <line x1="0" y1="4" x2="24" y2="4" strokeWidth="1.25" className="stroke-muted-foreground" />
              </svg>
              waits for
            </li>
          )}
          {cycle.some(Boolean) && (
            <li className="flex items-center gap-1.5">
              <svg width="24" height="8" aria-hidden>
                <line x1="0" y1="4" x2="24" y2="4" strokeWidth="2.5" strokeDasharray="6 3" className="stroke-bad" />
              </svg>
              cycle
            </li>
          )}
        </ul>
      )}
    </div>
  );
}
