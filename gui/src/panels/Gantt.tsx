import type { ScheduleResult } from "@/lib/api";

export default function Gantt({ segments }: { segments: ScheduleResult["gantt"] }) {
  const total = segments[segments.length - 1].end;

  return (
    <div className="overflow-x-auto pb-1">
      <div className="flex min-w-full" style={{ width: `${total * 1.5}rem` }}>
        {segments.map((segment, index) => (
          <div
            key={segment.start}
            className="min-w-0"
            style={{ width: `${((segment.end - segment.start) / total) * 100}%` }}
          >
            <div
              data-seg={`${segment.start}-${segment.name}-${segment.end}`}
              title={`${segment.name}: ${segment.start} to ${segment.end}`}
              className={`overflow-hidden border border-ink py-2 text-center font-mono text-xs ${
                segment.pid === null ? "border-dashed text-muted-foreground" : "bg-subtle"
              }`}
            >
              {segment.name}
            </div>
            <div className="flex justify-between font-mono text-xs text-muted-foreground">
              <span>{segment.start}</span>
              {index === segments.length - 1 && <span>{segment.end}</span>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
