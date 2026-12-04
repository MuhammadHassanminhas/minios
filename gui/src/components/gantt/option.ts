import { format, graphic, type ComposeOption } from "echarts/core";
import type { CustomSeriesOption } from "echarts/charts";
import type { DataZoomComponentOption, GridComponentOption, TooltipComponentOption } from "echarts/components";
import type { CustomSeriesRenderItemAPI, CustomSeriesRenderItemParams, CustomSeriesRenderItemReturn } from "echarts";
import { pidColor, pidTextColor } from "@/lib/colors";
import type { ScheduleResult } from "@/lib/api";

export type Segment = ScheduleResult["gantt"][number];
export type GanttMode = "lanes" | "cpu";
export type Zoom = { x: [number, number]; y: [number, number] };

type Option = ComposeOption<CustomSeriesOption | DataZoomComponentOption | GridComponentOption | TooltipComponentOption>;
type Box = { x: number; y: number; width: number; height: number };

const FONT = 11;
const MAX_LANES = 16;
const LANE = 28;
const CPU_LANE = 44;
const CHROME = 64;

export interface Colors {
  fg: string;
  muted: string;
  border: string;
  input: string;
  bg: string;
  subtle: string;
  popover: string;
  popoverFg: string;
  mono: string;
}

export function themeColors(): Colors {
  const style = getComputedStyle(document.documentElement);
  const read = (name: string) => style.getPropertyValue(`--${name}`).trim();
  return {
    fg: read("foreground"),
    muted: read("muted-foreground"),
    border: read("border"),
    input: read("input"),
    bg: read("background"),
    subtle: read("muted"),
    popover: read("popover"),
    popoverFg: read("popover-foreground"),
    mono: `${read("font-geist-mono") || "monospace"}, ui-monospace, monospace`,
  };
}

export interface Lanes {
  names: string[];
  of: (segment: Segment) => number;
}

export function laneLayout(segments: Segment[], mode: GanttMode): Lanes {
  if (mode === "cpu") {
    return { names: ["CPU"], of: () => 0 };
  }
  const names = new Map<number, string>();
  for (const segment of segments) {
    if (segment.pid !== null && !names.has(segment.pid)) {
      names.set(segment.pid, segment.name);
    }
  }
  const pids = [...names.keys()].sort((a, b) => a - b);
  const index = new Map(pids.map((pid, at) => [pid, at]));
  const idle = segments.some((segment) => segment.pid === null) ? ["IDLE"] : [];
  return {
    names: [...pids.map((pid) => names.get(pid) ?? String(pid)), ...idle],
    of: (segment) => (segment.pid === null ? pids.length : (index.get(segment.pid) ?? 0)),
  };
}

export function chartHeight(lanes: number, slider = true) {
  return CHROME - (slider ? 0 : 28) + (lanes === 1 ? CPU_LANE : Math.min(lanes, MAX_LANES) * LANE);
}

function tickLabel(value: number) {
  const whole = Math.round(value);
  return Math.abs(value - whole) < 1e-6 ? String(whole) : "";
}

let context: CanvasRenderingContext2D | null = null;

function textWidth(text: string, font: string) {
  context ??= document.createElement("canvas").getContext("2d");
  if (!context) {
    return text.length * FONT;
  }
  context.font = font;
  return context.measureText(text).width;
}

function gridBox(params: CustomSeriesRenderItemParams) {
  return params.coordSys as unknown as Box;
}

function barRenderer(segments: Segment[], colors: Colors, until: number | null, highlight: number | null) {
  const font = `${FONT}px ${colors.mono}`;
  return (params: CustomSeriesRenderItemParams, api: CustomSeriesRenderItemAPI): CustomSeriesRenderItemReturn => {
    const segment = segments[api.value(3) as number];
    const end = until === null ? segment.end : Math.min(segment.end, until);
    if (end <= segment.start) {
      return null;
    }
    const lane = api.value(0) as number;
    const [x0, middle] = api.coord([segment.start, lane]);
    const [x1] = api.coord([end, lane]);
    const band = (api.size?.([0, 1]) as number[])[1];
    const height = Math.min(band * 0.72, 30);
    const box = graphic.clipRectByRect({ x: x0, y: middle - height / 2, width: x1 - x0, height }, gridBox(params));
    if (!box || box.width <= 0) {
      return null;
    }
    const idle = segment.pid === null;
    const lit = highlight !== null && segment.pid === highlight;
    const opacity = highlight !== null && !lit ? 0.3 : 1;
    const fill = idle ? "none" : pidColor(segment.pid as number);
    const children: NonNullable<CustomSeriesRenderItemReturn>[] = [
      {
        type: "rect",
        shape: box,
        style: idle
          ? { fill, stroke: colors.muted, lineWidth: 1, lineDash: [4, 3], opacity }
          : { fill, stroke: lit ? colors.fg : colors.bg, lineWidth: lit ? 2 : box.width >= 4 ? 1 : 0, opacity },
      },
    ];
    const fits = box.height >= FONT + 4 && box.width >= textWidth(segment.name, font) + 8;
    if (fits) {
      children.push({
        type: "text",
        silent: true,
        style: {
          text: segment.name,
          x: box.x + box.width / 2,
          y: box.y + box.height / 2,
          align: "center",
          verticalAlign: "middle",
          font,
          fill: idle ? colors.muted : pidTextColor(segment.pid as number),
          opacity,
        },
      });
    }
    return { type: "group", children } as CustomSeriesRenderItemReturn;
  };
}

function cursorRenderer(colors: Colors) {
  return (params: CustomSeriesRenderItemParams, api: CustomSeriesRenderItemAPI): CustomSeriesRenderItemReturn => {
    const grid = gridBox(params);
    const [x] = api.coord([api.value(0), 0]);
    if (x < grid.x - 0.5 || x > grid.x + grid.width + 0.5) {
      return null;
    }
    return {
      type: "line",
      silent: true,
      shape: { x1: x, y1: grid.y, x2: x, y2: grid.y + grid.height },
      style: { stroke: colors.fg, lineWidth: 1.5 },
    };
  };
}

function tooltipText(segment: Segment) {
  const name = format.encodeHTML(segment.name);
  const head = segment.pid === null ? `<b>${name}</b>` : `<b>${name}</b> · PID ${segment.pid}`;
  return `${head}<br/>start ${segment.start} · end ${segment.end} · ${segment.end - segment.start} ticks`;
}

export interface SeriesInput {
  segments: Segment[];
  lanes: Lanes;
  colors: Colors;
  until: number | null;
  highlight: number | null;
}

export function ganttSeries({ segments, lanes, colors, until, highlight }: SeriesInput): CustomSeriesOption[] {
  return [
    {
      type: "custom",
      id: "bars",
      renderItem: barRenderer(segments, colors, until, highlight),
      encode: { x: [1, 2], y: 0 },
      data: segments.map((segment, index) => [lanes.of(segment), segment.start, segment.end, index, segment.pid ?? -1]),
      tooltip: {
        formatter: (item) => tooltipText(segments[(item as { value: number[] }).value[3]]),
      },
    },
    {
      type: "custom",
      id: "cursor",
      silent: true,
      renderItem: cursorRenderer(colors),
      encode: { x: 0, y: 1 },
      data: until === null ? [] : [[until, 0]],
      tooltip: { show: false },
    },
  ];
}

export interface OptionInput extends SeriesInput {
  max: number;
  zoom: Zoom;
  animate: boolean;
  slider: boolean;
}

export function ganttOption(input: OptionInput): Option {
  const { colors, lanes, max, zoom, animate } = input;
  const bottom = input.slider ? 56 : 28;
  const scroll = lanes.names.length > MAX_LANES;
  const axisText = { color: colors.muted, fontFamily: colors.mono, fontSize: FONT };
  const handle = { color: colors.bg, borderColor: colors.input };
  const slider = {
    type: "slider" as const,
    showDetail: false,
    showDataShadow: false,
    filterMode: "weakFilter" as const,
    backgroundColor: "transparent",
    borderColor: colors.border,
    fillerColor: colors.subtle,
    handleStyle: handle,
    moveHandleSize: 6,
    moveHandleStyle: { color: colors.border, opacity: 1 },
    emphasis: { handleStyle: { borderColor: colors.fg }, moveHandleStyle: { color: colors.fg, opacity: 1 } },
  };
  const dataZoom: DataZoomComponentOption[] = [
    { type: "inside", id: "x-inside", xAxisIndex: 0, filterMode: "weakFilter", minValueSpan: 2, start: zoom.x[0], end: zoom.x[1] },
  ];
  if (input.slider) {
    dataZoom.push({ ...slider, id: "x-slider", xAxisIndex: 0, bottom: 8, height: 16, minValueSpan: 2 });
  }
  if (scroll) {
    dataZoom.push({ ...slider, id: "y-slider", yAxisIndex: 0, right: 8, width: 12, top: 8, bottom, zoomLock: true, brushSelect: false, start: zoom.y[0], end: zoom.y[1] });
  }
  return {
    animation: animate,
    animationDuration: 180,
    animationDurationUpdate: 120,
    animationEasing: "cubicOut",
    textStyle: { fontFamily: colors.mono },
    grid: { left: 64, right: scroll ? 32 : 16, top: 8, bottom },
    tooltip: {
      confine: true,
      transitionDuration: 0,
      backgroundColor: colors.popover,
      borderColor: colors.border,
      borderWidth: 1,
      padding: [6, 8],
      textStyle: { color: colors.popoverFg, fontFamily: colors.mono, fontSize: 12 },
      extraCssText: "box-shadow: 0 2px 8px rgb(0 0 0 / 0.12); border-radius: 6px;",
    },
    xAxis: {
      type: "value",
      min: 0,
      max,
      minInterval: 1,
      axisLine: { show: true, lineStyle: { color: colors.border } },
      axisTick: { lineStyle: { color: colors.border } },
      splitLine: { lineStyle: { color: colors.border } },
      axisLabel: { ...axisText, hideOverlap: true, formatter: tickLabel },
    },
    yAxis: {
      type: "category",
      data: lanes.names,
      inverse: true,
      axisTick: { show: false },
      axisLine: { lineStyle: { color: colors.border } },
      axisLabel: { ...axisText, width: 52, overflow: "truncate" },
    },
    dataZoom,
    series: ganttSeries(input),
  };
}

export function initialZoom(lanes: number): Zoom {
  return { x: [0, 100], y: [0, lanes > MAX_LANES ? (MAX_LANES / lanes) * 100 : 100] };
}
