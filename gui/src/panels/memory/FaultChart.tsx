"use client";

import { useEffect, useRef } from "react";
import { BarChart } from "echarts/charts";
import { GridComponent } from "echarts/components";
import { init, use } from "echarts/core";
import { SVGRenderer } from "echarts/renderers";

use([BarChart, GridComponent, SVGRenderer]);

function token(name: string) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

export default function FaultChart({ counts }: { counts: { algo: string; faults: number }[] }) {
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = box.current;
    if (!element) {
      return;
    }
    const chart = init(element, null, { renderer: "svg" });
    const draw = () => {
      const text = token("--foreground");
      const muted = token("--muted-foreground");
      const mono = getComputedStyle(element).fontFamily;
      chart.setOption(
        {
          animation: false,
          aria: { enabled: false },
          grid: { left: 40, right: 32, top: 4, bottom: 4 },
          xAxis: { type: "value", show: false },
          yAxis: {
            type: "category",
            inverse: true,
            data: counts.map((count) => count.algo.toUpperCase()),
            axisLine: { show: false },
            axisTick: { show: false },
            axisLabel: { color: muted, fontFamily: mono },
          },
          series: [
            {
              type: "bar",
              data: counts.map((count) => count.faults),
              barWidth: 14,
              silent: true,
              itemStyle: { color: token("--chart-1"), borderRadius: 2 },
              label: { show: true, position: "right", color: text, fontFamily: mono },
            },
          ],
        },
        true,
      );
    };
    draw();
    const watcher = new MutationObserver(draw);
    watcher.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    const sizer = new ResizeObserver(() => chart.resize());
    sizer.observe(element);
    return () => {
      watcher.disconnect();
      sizer.disconnect();
      chart.dispose();
    };
  }, [counts]);

  const label = counts.map((count) => `${count.algo.toUpperCase()} ${count.faults}`).join(", ");
  return (
    <div
      ref={box}
      role="img"
      aria-label={`Faults: ${label}`}
      className="w-full font-mono"
      style={{ height: counts.length * 28 + 8 }}
    />
  );
}
