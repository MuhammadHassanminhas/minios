"use client";

import { useCallback, useMemo } from "react";
import { ChartFrame, type ChartRow } from "./chart-frame";
import { EChart, escapeHtml, tooltipStyle, type ChartOption, type Palette } from "./echart";

type FileRow = Record<string, string>;

const METRIC = "avg_wt";
const WIDE = 768;

function algoName(row: FileRow) {
  return row.quantum ? `${row.algo} q=${row.quantum}` : row.algo;
}

function groups(summary: FileRow[]) {
  const rows = summary.filter((row) => row.metric === METRIC);
  const workloads = [...new Set(rows.map((row) => row.workload))];
  return workloads.map((workload) => ({ workload, rows: rows.filter((row) => row.workload === workload) }));
}

type Group = ReturnType<typeof groups>[number];

function benchOption(sets: Group[], palette: Palette, width: number, height: number): ChartOption {
  const wide = width >= WIDE;
  const across = wide ? Math.max(sets.length, 1) : 1;
  const down = wide ? 1 : Math.max(sets.length, 1);
  const cellWidth = width / across;
  const cellHeight = height / down;
  const text = { color: palette.muted, fontFamily: palette.mono, fontSize: 11 };
  const place = (index: number) => ({ left: (wide ? index : 0) * cellWidth, top: (wide ? 0 : index) * cellHeight });
  return {
    animation: false,
    textStyle: { fontFamily: palette.sans },
    tooltip: tooltipStyle(palette),
    title: sets.map((set, index) => ({
      text: set.workload,
      left: place(index).left + 8,
      top: place(index).top + 4,
      textStyle: { color: palette.foreground, fontSize: 12, fontWeight: 500, fontFamily: palette.sans },
    })),
    grid: sets.map((_, index) => ({
      left: place(index).left + 8,
      top: place(index).top + 30,
      width: cellWidth - 88,
      height: cellHeight - 44,
      containLabel: true,
    })),
    xAxis: sets.map((_, index) => ({
      type: "value",
      gridIndex: index,
      axisLabel: { ...text, hideOverlap: true },
      splitLine: { lineStyle: { color: palette.border } },
    })),
    yAxis: sets.map((set, index) => ({
      type: "category",
      gridIndex: index,
      inverse: true,
      data: set.rows.map(algoName),
      axisLabel: { ...text, color: palette.foreground },
      axisLine: { lineStyle: { color: palette.axis } },
      axisTick: { show: false },
    })),
    series: sets.map((set, index) => ({
      type: "bar",
      name: set.workload,
      xAxisIndex: index,
      yAxisIndex: index,
      barMaxWidth: 14,
      itemStyle: { color: palette.series[0], borderRadius: [0, 2, 2, 0] },
      emphasis: { itemStyle: { color: palette.series[0], opacity: 0.8 } },
      label: { show: true, position: "right", ...text, formatter: (params) => (params.data as { mean: string }).mean },
      data: set.rows.map((row) => ({ value: Number(row.mean), mean: row.mean, tip: tip(row) })),
      tooltip: { formatter: (params) => (params.data as { tip: string }).tip },
    })),
  };
}

function tip(row: FileRow) {
  return [`${row.workload} ${algoName(row)}`, `${METRIC} mean ${row.mean}`].map(escapeHtml).join("<br/>");
}

export function BenchChart({ summary }: { summary: FileRow[] }) {
  const sets = useMemo(() => groups(summary), [summary]);
  const build = useCallback((palette: Palette, width: number, height: number) => benchOption(sets, palette, width, height), [sets]);
  const table: ChartRow[] = sets.flatMap((set) =>
    set.rows.map((row) => ({
      id: `${row.workload}-${row.algo}-${row.quantum || "-"}`,
      cells: [row.workload, row.algo, row.quantum, row.mean],
    })),
  );
  if (!sets.length) {
    return null;
  }
  return (
    <ChartFrame title="AVG WT by algorithm" dataLabel="AVG WT chart data" columns={["workload", "algo", "quantum", "mean"]} rows={table} numericFrom={2}>
      <div className="@container">
        <EChart build={build} label="Bar chart of mean AVG WT per algorithm for each workload" className="h-[780px] @3xl:h-[320px]" />
      </div>
    </ChartFrame>
  );
}
