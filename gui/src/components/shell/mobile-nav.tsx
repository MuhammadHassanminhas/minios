"use client";

import { useEffect, useRef } from "react";
import { PANELS, type Panel } from "@/lib/panels";
import { cn } from "@/lib/utils";
import { openWithSpace } from "./hooks";

export function MobileNav({ current }: { current: Panel }) {
  const active = useRef<HTMLAnchorElement>(null);
  useEffect(() => {
    active.current?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [current.id]);

  return (
    <nav aria-label="Panels, compact" className="shrink-0 border-b md:hidden">
      <ul className="flex gap-1 overflow-x-auto px-2 py-1.5 [scrollbar-width:thin]">
        {PANELS.map((panel) => {
          const isActive = panel.id === current.id;
          return (
            <li key={panel.id} className="shrink-0">
              <a
                ref={isActive ? active : undefined}
                href={`#${panel.id}`}
                aria-current={isActive ? "page" : undefined}
                onKeyDown={openWithSpace}
                className={cn(
                  "flex h-8 items-center rounded-md px-3 text-sm whitespace-nowrap transition-colors duration-150 ease-out",
                  isActive
                    ? "bg-accent font-medium text-accent-foreground"
                    : "text-muted-foreground hover:bg-accent hover:text-accent-foreground",
                )}
              >
                {panel.title}
              </a>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
