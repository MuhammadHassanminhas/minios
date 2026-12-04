import { useCallback, useEffect, useState, type KeyboardEvent as ReactKeyboardEvent } from "react";
import { SIDEBAR_KEY } from "@/lib/boot";
import { panelFromHash, type PanelId } from "@/lib/panels";

export function useHashPanel() {
  const [panel, setPanel] = useState(() => panelFromHash(window.location.hash));
  useEffect(() => {
    const follow = () => setPanel(panelFromHash(window.location.hash));
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  const open = useCallback((id: PanelId) => {
    window.location.hash = id;
  }, []);
  return [panel, open] as const;
}

export function useSidebarState() {
  const [open, setOpen] = useState(() => localStorage.getItem(SIDEBAR_KEY) !== "collapsed");
  const update = useCallback((next: boolean) => {
    const state = next ? "expanded" : "collapsed";
    localStorage.setItem(SIDEBAR_KEY, state);
    document.documentElement.dataset.sidebar = state;
    setOpen(next);
  }, []);
  return [open, update] as const;
}

export function useHotkey(key: string, run: () => void) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === key) {
        event.preventDefault();
        run();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [key, run]);
}

export function openWithSpace(event: ReactKeyboardEvent<HTMLAnchorElement>) {
  if (event.key === " ") {
    event.preventDefault();
    event.currentTarget.click();
  }
}
