import { cn } from "@/lib/utils";
import type { Segment } from "./option";

interface SegmentTableProps {
  segments: Segment[];
  label: string;
  hidden?: boolean;
  mark?: boolean;
  highlight?: number | null;
  onHover?: (pid: number | null) => void;
}

const HEAD = "sticky top-0 border-b bg-card px-3 py-1.5 font-sans font-medium text-muted-foreground";

export function SegmentTable({ segments, label, hidden, mark, highlight = null, onHover }: SegmentTableProps) {
  return (
    <div hidden={hidden} role="region" aria-label={label} tabIndex={0} className="max-h-72 overflow-auto rounded-md border">
      <table aria-label={label} className="w-full font-mono text-xs tabular-nums">
        <thead>
          <tr>
            <th scope="col" className={cn(HEAD, "text-left")}>
              Name
            </th>
            <th scope="col" className={cn(HEAD, "text-right")}>
              Start
            </th>
            <th scope="col" className={cn(HEAD, "text-right")}>
              End
            </th>
          </tr>
        </thead>
        <tbody>
          {segments.map((segment) => (
            <tr
              key={segment.start}
              data-seg={mark ? `${segment.start}-${segment.name}-${segment.end}` : undefined}
              onMouseEnter={() => onHover?.(segment.pid)}
              onMouseLeave={() => onHover?.(null)}
              className={cn(
                "border-b last:border-b-0",
                segment.pid === null && "text-muted-foreground",
                highlight !== null && segment.pid === highlight && "bg-muted",
              )}
            >
              <td className="px-3 py-1">{segment.name}</td>
              <td className="px-3 py-1 text-right">{segment.start}</td>
              <td className="px-3 py-1 text-right">{segment.end}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
