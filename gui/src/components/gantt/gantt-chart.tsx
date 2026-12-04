"use client";

import { useEffect, useMemo, useRef } from "react";
import { connect, init, use, type EChartsType } from "echarts/core";
import { CustomChart } from "echarts/charts";
import { DataZoomInsideComponent, DataZoomSliderComponent, GridComponent, TooltipComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
import { useReducedMotion, useThemeName } from "./hooks";
import {
  chartHeight,
  ganttOption,
  ganttSeries,
  initialZoom,
  laneLayout,
  themeColors,
  type GanttMode,
  type Segment,
  type Zoom,
} from "./option";

use([CustomChart, DataZoomInsideComponent, DataZoomSliderComponent, GridComponent, TooltipComponent, SVGRenderer]);

export interface GanttChartProps {
  segments: Segment[];
  mode: GanttMode;
  label: string;
  max?: number;
  until?: number | null;
  highlight?: number | null;
  onHover?: (pid: number | null) => void;
  group?: string;
  zoomKey?: number;
  slider?: boolean;
}

type ZoomState = { id?: string; start?: number; end?: number };

function currentZoom(chart: EChartsType, fallback: Zoom): Zoom {
  const zooms = (chart.getOption()?.dataZoom ?? []) as ZoomState[];
  const pick = (id: string, base: [number, number]): [number, number] => {
    const zoom = zooms.find((item) => item.id === id);
    return zoom?.start !== undefined && zoom.end !== undefined ? [zoom.start, zoom.end] : base;
  };
  return { x: pick("x-inside", fallback.x), y: pick("y-slider", fallback.y) };
}

export function GanttChart(props: GanttChartProps) {
  const { segments, mode, label, max, until = null, highlight = null, onHover, group, zoomKey = 0, slider = true } = props;
  const box = useRef<HTMLDivElement>(null);
  const chart = useRef<EChartsType | null>(null);
  const hover = useRef(onHover);
  const laneCount = useRef(0);
  const theme = useThemeName();
  const reduced = useReducedMotion();
  const lanes = useMemo(() => laneLayout(segments, mode), [segments, mode]);
  const end = max ?? segments.at(-1)?.end ?? 0;

  useEffect(() => {
    hover.current = onHover;
  }, [onHover]);

  useEffect(() => {
    const node = box.current;
    if (!node) {
      return;
    }
    const instance = init(node, null, { renderer: "svg" });
    chart.current = instance;
    let last: number | null = null;
    const emit = (pid: number | null) => {
      if (pid !== last) {
        last = pid;
        hover.current?.(pid);
      }
    };
    instance.on("mouseover", { seriesIndex: 0 }, (event) => {
      const pid = (event.value as number[])[4];
      emit(pid >= 0 ? pid : null);
    });
    instance.on("mouseout", { seriesIndex: 0 }, () => emit(null));
    instance.on("globalout", () => emit(null));
    const observer = new ResizeObserver(() => {
      if (node.clientWidth > 0) {
        instance.resize();
      }
    });
    observer.observe(node);
    return () => {
      observer.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    const instance = chart.current;
    if (instance && group) {
      instance.group = group;
      connect(group);
    }
  }, [group]);

  useEffect(() => {
    const instance = chart.current;
    if (!instance) {
      return;
    }
    const count = lanes.names.length;
    const base = initialZoom(count);
    const now = currentZoom(instance, base);
    const zoom = { x: now.x, y: laneCount.current === count ? now.y : base.y };
    laneCount.current = count;
    const colors = themeColors();
    instance.setOption(
      ganttOption({ segments, lanes, colors, until: null, highlight: null, max: end, zoom, animate: !reduced, slider }),
      { notMerge: true },
    );
  }, [segments, lanes, end, theme, reduced, slider]);

  useEffect(() => {
    chart.current?.setOption({ series: ganttSeries({ segments, lanes, colors: themeColors(), until, highlight }) });
  }, [segments, lanes, until, highlight, theme, reduced]);

  useEffect(() => {
    const instance = chart.current;
    if (!instance || zoomKey === 0) {
      return;
    }
    const base = initialZoom(laneCount.current);
    instance.dispatchAction({ type: "dataZoom", dataZoomId: "x-inside", start: base.x[0], end: base.x[1] });
    instance.dispatchAction({ type: "dataZoom", dataZoomId: "y-slider", start: base.y[0], end: base.y[1] });
  }, [zoomKey]);

  return (
    <div
      ref={box}
      role="img"
      aria-label={label}
      className="w-full min-w-0"
      style={{ height: chartHeight(lanes.names.length, slider) }}
    />
  );
}
