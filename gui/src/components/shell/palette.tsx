"use client";

import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { GROUPS, PANELS, type PanelId } from "@/lib/panels";
import { PANEL_ICONS } from "./icons";

interface PaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onPick: (id: PanelId) => void;
}

export function Palette({ open, onOpenChange, onPick }: PaletteProps) {
  const pick = (id: PanelId) => {
    onOpenChange(false);
    onPick(id);
  };
  return (
    <CommandDialog open={open} onOpenChange={onOpenChange} title="Go to panel" description="Type a panel name">
      <CommandInput placeholder="Go to panel" />
      <CommandList>
        <CommandEmpty>No panel found.</CommandEmpty>
        {GROUPS.map((group) => (
          <CommandGroup key={group} heading={group}>
            {PANELS.filter((panel) => panel.group === group).map((panel) => {
              const Icon = PANEL_ICONS[panel.id];
              return (
                <CommandItem key={panel.id} value={panel.title} onSelect={() => pick(panel.id)}>
                  <Icon aria-hidden />
                  {panel.title}
                </CommandItem>
              );
            })}
          </CommandGroup>
        ))}
      </CommandList>
    </CommandDialog>
  );
}
