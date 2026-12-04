"use client";

import { useCallback, useState } from "react";
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar";
import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { useTheme } from "@/lib/theme";
import { AppSidebar } from "./app-sidebar";
import { useHashPanel, useHotkey, useSidebarState } from "./hooks";
import { MobileNav } from "./mobile-nav";
import { Palette } from "./palette";
import { PanelHost } from "./panel-host";
import StatusBar from "./status-bar";
import { TopBar } from "./top-bar";

export default function Shell() {
  const { theme, toggle } = useTheme();
  const [panel, open] = useHashPanel();
  const [sidebarOpen, setSidebarOpen] = useSidebarState();
  const [paletteOpen, setPaletteOpen] = useState(false);
  useHotkey(
    "k",
    useCallback(() => setPaletteOpen((value) => !value), []),
  );

  return (
    <TooltipProvider delayDuration={400}>
      <SidebarProvider open={sidebarOpen} onOpenChange={setSidebarOpen}>
        <AppSidebar current={panel} />
        <SidebarInset className="h-svh min-w-0">
          <TopBar panel={panel} theme={theme} onTheme={toggle} onPalette={() => setPaletteOpen(true)} />
          <MobileNav current={panel} />
          <main className="min-w-0 flex-1 overflow-auto p-4 md:p-6">
            <PanelHost current={panel.id} />
          </main>
          <StatusBar />
        </SidebarInset>
        <Palette open={paletteOpen} onOpenChange={setPaletteOpen} onPick={open} />
        <Toaster theme={theme} position="bottom-right" />
      </SidebarProvider>
    </TooltipProvider>
  );
}
