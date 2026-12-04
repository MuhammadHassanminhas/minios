"use client";

import { Cpu } from "lucide-react";
import type { KeyboardEvent } from "react";
import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from "@/components/ui/sidebar";
import { GROUPS, PANELS, type Panel } from "@/lib/panels";
import { PANEL_ICONS } from "./icons";

function openWithSpace(event: KeyboardEvent<HTMLAnchorElement>) {
  if (event.key === " ") {
    event.preventDefault();
    event.currentTarget.click();
  }
}

export function AppSidebar({ current }: { current: Panel }) {
  const { setOpenMobile } = useSidebar();
  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="h-12 flex-row items-center gap-2 border-b px-3 group-data-[collapsible=icon]:px-2">
        <span className="flex size-7 shrink-0 items-center justify-center rounded-md bg-primary text-primary-foreground">
          <Cpu className="size-4" aria-hidden />
        </span>
        <span className="truncate text-sm font-semibold group-data-[collapsible=icon]:hidden">MiniOS</span>
      </SidebarHeader>
      <SidebarContent>
        <nav aria-label="Panels">
          {GROUPS.map((group) => (
            <SidebarGroup key={group} className="py-1">
              <SidebarGroupLabel>{group}</SidebarGroupLabel>
              <SidebarMenu>
                {PANELS.filter((panel) => panel.group === group).map((panel) => {
                  const Icon = PANEL_ICONS[panel.id];
                  const active = panel.id === current.id;
                  return (
                    <SidebarMenuItem key={panel.id}>
                      <SidebarMenuButton asChild isActive={active} tooltip={panel.title}>
                        <a
                          href={`#${panel.id}`}
                          aria-current={active ? "page" : undefined}
                          onKeyDown={openWithSpace}
                          onClick={() => setOpenMobile(false)}
                        >
                          <Icon aria-hidden />
                          <span>{panel.title}</span>
                        </a>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  );
                })}
              </SidebarMenu>
            </SidebarGroup>
          ))}
        </nav>
      </SidebarContent>
    </Sidebar>
  );
}
