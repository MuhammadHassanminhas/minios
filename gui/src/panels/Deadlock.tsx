import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Banker } from "./deadlock/banker";
import { Detection } from "./deadlock/detection";

const TABS = [
  ["banker", "Banker"],
  ["detection", "Detection"],
] as const;

export default function Deadlock() {
  const [tab, setTab] = useState("banker");

  return (
    <div className="flex min-w-0 flex-col gap-3">
      <div className="flex w-fit gap-1 rounded-lg bg-muted p-[3px]">
        {TABS.map(([id, title]) => (
          <Button
            key={id}
            type="button"
            size="sm"
            variant="ghost"
            data-tab={id}
            aria-pressed={tab === id}
            onClick={() => setTab(id)}
            className="h-7 text-muted-foreground aria-pressed:bg-background aria-pressed:text-foreground border border-transparent aria-pressed:border-border"
          >
            {title}
          </Button>
        ))}
      </div>
      <div hidden={tab !== "banker"}>
        <Banker />
      </div>
      <div hidden={tab !== "detection"}>
        <Detection />
      </div>
    </div>
  );
}
