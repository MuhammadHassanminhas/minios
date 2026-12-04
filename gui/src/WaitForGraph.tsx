const SIZE = 320;
const RADIUS = 18;

function place(index: number, total: number) {
  const angle = (2 * Math.PI * index) / total - Math.PI / 2;
  return { x: SIZE / 2 + 120 * Math.cos(angle), y: SIZE / 2 + 120 * Math.sin(angle) };
}

function arrow(from: { x: number; y: number }, to: { x: number; y: number }) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const length = Math.hypot(dx, dy);
  const bend = { x: (from.x + to.x) / 2 + (-dy / length) * 22, y: (from.y + to.y) / 2 + (dx / length) * 22 };
  const trim = (point: { x: number; y: number }, gap: number) => {
    const distance = Math.hypot(bend.x - point.x, bend.y - point.y);
    return `${point.x + ((bend.x - point.x) / distance) * gap} ${point.y + ((bend.y - point.y) / distance) * gap}`;
  };
  return `M ${trim(from, RADIUS)} Q ${bend.x} ${bend.y} ${trim(to, RADIUS + 2)}`;
}

interface Props {
  nodes: number;
  deadlocked: number[];
  edges: [number, number][];
}

export default function WaitForGraph({ nodes, deadlocked, edges }: Props) {
  const points = Array.from({ length: nodes }, (_, pid) => place(pid, nodes));

  return (
    <svg viewBox={`0 0 ${SIZE} ${SIZE}`} role="img" aria-label="Wait-for graph" className="w-full max-w-md">
      <defs>
        <marker id="wait-head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M0 0L10 5L0 10z" className="fill-ink" />
        </marker>
      </defs>
      {edges.map(([from, to]) => (
        <path
          key={`${from}->${to}`}
          data-edge={`${from}->${to}`}
          d={arrow(points[from], points[to])}
          markerEnd="url(#wait-head)"
          className="fill-none stroke-ink"
        />
      ))}
      {points.map((point, pid) => {
        const stuck = deadlocked.includes(pid);
        return (
          <g key={pid} data-node={pid} data-deadlocked={stuck}>
            <circle
              cx={point.x}
              cy={point.y}
              r={RADIUS}
              strokeWidth={stuck ? 3 : 1}
              className={stuck ? "fill-subtle stroke-bad" : "fill-page stroke-ink"}
            />
            <text x={point.x} y={point.y + 4} textAnchor="middle" className="fill-ink font-mono text-xs">
              P{pid}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
