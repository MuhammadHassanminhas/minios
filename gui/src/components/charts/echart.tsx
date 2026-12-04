"use client";

import { useEffect, useRef } from "react";
import { BarChart, ScatterChart, type BarSeriesOption, type ScatterSeriesOption } from "echarts/charts";
import {
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent,
  type GridComponentOption,
  type LegendComponentOption,
  type TitleComponentOption,
  type TooltipComponentOption,
} from "echarts/components";
import { init, use, type ComposeOption, type EChartsType } from "echarts/core";
import { SVGRenderer } from "echarts/renderers";
import { cn } from "@/lib/utils";

use([BarChart, ScatterChart, GridComponent, LegendComponent, TitleComponent, TooltipComponent, SVGRenderer]);

export type ChartOption = ComposeOption<
  BarSeriesOption | ScatterSeriesOption | GridComponentOption | LegendComponentOption | TitleComponentOption | TooltipComponentOption
>;

export interface Palette {
  foreground: string;
  muted: string;
  border: string;
  axis: string;
  popover: string;
  sans: string;
  mono: string;
  series: string[];
}

export function readPalette(): Palette {
  const style = getComputedStyle(document.documentElement);
  const token = (name: string) => style.getPropertyValue(`--${name}`).trim();
  return {
    foreground: token("foreground"),
    muted: token("muted-foreground"),
    border: token("border"),
    axis: token("input"),
    popover: token("popover"),
    sans: getComputedStyle(document.body).fontFamily,
    mono: `${token("font-geist-mono")}, ui-monospace, monospace`,
    series: [1, 2, 3, 4, 5].map((index) => token(`chart-${index}`)),
  };
}

export function escapeHtml(text: string) {
  return text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
}

export function tooltipStyle(palette: Palette): TooltipComponentOption {
  return {
    trigger: "item",
    backgroundColor: palette.popover,
    borderColor: palette.border,
    borderWidth: 1,
    padding: [6, 8],
    textStyle: { color: palette.foreground, fontFamily: palette.mono, fontSize: 12 },
  };
}

interface EChartProps {
  build: (palette: Palette, width: number, height: number) => ChartOption;
  label: string;
  className?: string;
}

export function EChart({ build, label, className }: EChartProps) {
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = box.current;
    if (!element) {
      return;
    }
    let chart: EChartsType | null = null;
    let width = 0;
    const draw = (force: boolean) => {
      if (!element.clientWidth || (!force && element.clientWidth === width)) {
        return;
      }
      width = element.clientWidth;
      chart ??= init(element, null, { renderer: "svg" });
      chart.resize();
      chart.setOption(build(readPalette(), width, element.clientHeight), true);
    };
    draw(true);
    const sizes = new ResizeObserver(() => draw(false));
    sizes.observe(element);
    const themes = new MutationObserver(() => draw(true));
    themes.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => {
      sizes.disconnect();
      themes.disconnect();
      chart?.dispose();
    };
  }, [build]);

  return <div ref={box} role="img" aria-label={label} className={cn("w-full min-w-0", className)} />;
}
