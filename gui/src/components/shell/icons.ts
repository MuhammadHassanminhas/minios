import {
  Activity,
  ChartColumn,
  ChartGantt,
  Compass,
  MemoryStick,
  Rows3,
  SquareTerminal,
  Waypoints,
  Workflow,
  type LucideIcon,
} from "lucide-react";
import type { PanelId } from "@/lib/panels";

export const PANEL_ICONS: Record<PanelId, LucideIcon> = {
  terminal: SquareTerminal,
  scheduler: ChartGantt,
  advisor: Compass,
  overview: Rows3,
  sync: Workflow,
  deadlock: Waypoints,
  memory: MemoryStick,
  probe: Activity,
  benchmark: ChartColumn,
};
