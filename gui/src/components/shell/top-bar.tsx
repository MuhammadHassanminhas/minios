"use client";

import { Moon, Search, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Kbd } from "@/components/ui/kbd";
import { Separator } from "@/components/ui/separator";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { Panel } from "@/lib/panels";
import type { Theme } from "@/lib/theme";

const MOD = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform) ? "⌘" : "Ctrl";

interface TopBarProps {
  panel: Panel;
  theme: Theme;
  onTheme: () => void;
  onPalette: () => void;
}

export function TopBar({ panel, theme, onTheme, onPalette }: TopBarProps) {
  const next = theme === "light" ? "Dark theme" : "Light theme";
  return (
    <header className="sticky top-0 z-10 flex h-12 shrink-0 items-center gap-2 border-b bg-background px-3">
      <SidebarTrigger aria-label="Toggle panels menu" />
      <Separator orientation="vertical" className="mx-1 data-[orientation=vertical]:h-4" />
      <h1 className="truncate text-sm font-semibold">{panel.title}</h1>
      <p className="hidden truncate text-muted-foreground lg:block">{panel.blurb}</p>
      <div className="ml-auto flex items-center gap-1">
        <Button variant="outline" size="sm" onClick={onPalette} className="gap-2 text-muted-foreground">
          <Search aria-hidden />
          <span className="hidden sm:inline">Go to</span>
          <Kbd className="hidden sm:inline-flex">{MOD} K</Kbd>
        </Button>
        <Tooltip>
          <TooltipTrigger asChild>
            <Button variant="ghost" size="icon" onClick={onTheme} aria-label={next}>
              {theme === "light" ? <Moon aria-hidden /> : <Sun aria-hidden />}
            </Button>
          </TooltipTrigger>
          <TooltipContent>{next}</TooltipContent>
        </Tooltip>
      </div>
    </header>
  );
}
