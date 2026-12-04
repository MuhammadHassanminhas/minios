"use client";

import { useCallback, useMemo } from "react";
import { ChartFrame, type ChartRow } from "./chart-frame";
import { EChart, escapeHtml, tooltipStyle, type ChartOption, type Palette } from "./echart";

type FileRow = Record<string, string>;

interface Point {
  row: FileRow;
  count: string;
}

interface Series {
  name: string;
  counter: string;
  points: Point[];
}

const SYMBOLS = ["circle", "diamond", "triangle", "rect"];

function probeSeries(rows: FileRow[]) {
  const counters = Object.keys(rows[0] ?? {}).filter((column) => column.endsWith("_ctxt"));
  const kinds = [...new Set(rows.map((row) => row.kind))];
  const series: Series[] = [];
  for (const kind of kinds) {
    for (const counter of counters) {
      const points = rows.filter((row) => row.kind === kind).map((row) => ({ row, count: row[counter] }));
      series.push({ name: `${kind} ${counter}`, counter, points });
    }
  }
  return { counters, series };
}

function tip(point: Point, counter: string) {
  const { run, pid, kind, nice } = point.row;
  return [`run ${run} pid ${pid} ${kind}`, `nice ${nice}`, `${counter} ${point.count}`].map(escapeHtml).join("<br/>");
}

function probeOption(series: Series[], counters: string[], nices: string[], palette: Palette, width: number): ChartOption {
  const counts = series.flatMap((item) => item.points.map((point) => Number(point.count)));
  const axisText = { color: palette.muted, fontFamily: palette.mono, fontSize: 11 };
  const axisLine = { lineStyle: { color: palette.axis } };
  const split = { lineStyle: { color: palette.border } };
  return {
    animation: false,
    textStyle: { fontFamily: palette.sans },
    color: palette.series,
    legend: { top: 0, left: 0, textStyle: { color: palette.foreground, fontSize: 12 }, itemWidth: 10, itemHeight: 10 },
    tooltip: tooltipStyle(palette),
    grid: { left: 8, right: 16, top: width < 600 ? 56 : 36, bottom: 28, containLabel: true },
    xAxis: {
      type: "category",
      data: nices,
      name: "nice",
      nameLocation: "middle",
      nameGap: 26,
      nameTextStyle: { color: palette.muted },
      axisLabel: axisText,
      axisLine,
      axisTick: { show: false },
      splitLine: { show: true, ...split },
    },
    yAxis: {
      type: counts.every((value) => value > 0) ? "log" : "value",
      axisLabel: axisText,
      axisLine: { show: true, ...axisLine },
      splitLine: split,
    },
    series: series.map((item, index) => ({
      type: "scatter",
      name: item.name,
      symbol: SYMBOLS[counters.indexOf(item.counter) % SYMBOLS.length],
      symbolSize: 9,
      symbolOffset: [(index - (series.length - 1) / 2) * 12, 0],
      itemStyle: { opacity: 0.85 },
      emphasis: { scale: 1.4 },
      data: item.points.map((point) => ({
        value: [point.row.nice, Number(point.count)],
        tip: tip(point, item.counter),
      })),
      tooltip: { formatter: (params) => (params.data as { tip: string }).tip },
    })),
  };
}

export function ProbeChart({ rows }: { rows: FileRow[] }) {
  const { counters, series } = useMemo(() => probeSeries(rows), [rows]);
  const nices = useMemo(() => [...new Set(rows.map((row) => row.nice))], [rows]);
  const build = useCallback(
    (palette: Palette, width: number) => probeOption(series, counters, nices, palette, width),
    [series, counters, nices],
  );
  const table: ChartRow[] = series.flatMap((item) =>
    item.points.map((point) => ({
      id: `${point.row.run}-${point.row.pid}-${item.counter}`,
      cells: [point.row.run, point.row.pid, point.row.kind, item.counter, point.row.nice, point.count],
    })),
  );
  if (!rows.length || !("nice" in rows[0]) || !counters.length) {
    return null;
  }
  return (
    <ChartFrame
      title="Nice vs context switches"
      dataLabel="Nice vs context switches data"
      columns={["run", "pid", "kind", "counter", "nice", "count"]}
      rows={table}
      numericFrom={4}
    >
      <EChart build={build} label="Scatter chart of context switches (log scale) against nice per probe run" className="h-80" />
    </ChartFrame>
  );
}
