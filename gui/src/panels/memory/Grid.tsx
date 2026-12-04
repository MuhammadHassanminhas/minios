import type { PageReplacement } from "@/lib/api";
import { cn } from "@/lib/utils";

type Result = PageReplacement["results"][number];

interface GridProps {
  result: Result;
  refs: (number | string)[];
  cursor: number | null;
}

export default function Grid({ result, refs, cursor }: GridProps) {
  const columns = result.frames_over_time;
  const faults = refs.map((page, step) => step === 0 || !columns[step - 1].includes(Number(page)));
  const loaded = columns.map((column, step) =>
    column.map((page, slot) => faults[step] && page !== null && (step === 0 ? true : columns[step - 1][slot] !== page)),
  );
  const later = (step: number) => cursor !== null && step > cursor;

  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <h3 className="flex items-baseline gap-2 text-sm">
        <span className="font-medium">{result.algo.toUpperCase()}</span>
        <span className="text-muted-foreground">faults</span>
        <span data-metric={`${result.algo}-faults`} className="font-mono font-semibold tabular-nums">
          {result.faults}
        </span>
      </h3>
      <div className="overflow-x-auto [scrollbar-color:var(--border)_transparent]">
        <table aria-label={`${result.algo.toUpperCase()} frames`} className="border-separate border-spacing-0 font-mono text-sm tabular-nums">
          <thead>
            <tr>
              <td className="pr-2 text-xs text-muted-foreground" />
              {refs.map((page, step) => (
                <th
                  key={step}
                  scope="col"
                  data-fault={faults[step] ? "1" : undefined}
                  className={cn(
                    "h-10 min-w-8 border-b px-1 text-center align-top font-semibold",
                    faults[step] && !later(step) ? "text-bad" : "text-foreground",
                    cursor === step && "bg-muted",
                  )}
                >
                  {page}
                  <span className="block text-[11px] leading-3 font-normal">{faults[step] && !later(step) ? "F" : ""}</span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {columns[0].map((_, slot) => (
              <tr key={slot}>
                <td className="pr-2 text-right text-xs text-muted-foreground">f{slot}</td>
                {columns.map((column, step) => (
                  <td
                    key={step}
                    data-cell={`${result.algo}-${step}-${slot}`}
                    className={cn(
                      "h-8 min-w-8 border-r border-b px-1 text-center",
                      step === 0 && "border-l",
                      later(step)
                        ? "text-transparent"
                        : loaded[step][slot]
                          ? "bg-bad/15 font-bold text-bad"
                          : cursor === step && "bg-muted",
                    )}
                  >
                    {column[slot]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
