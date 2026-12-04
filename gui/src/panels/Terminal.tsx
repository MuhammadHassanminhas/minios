"use client";

import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Eraser } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Kbd } from "@/components/ui/kbd";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { api } from "@/lib/api";
import { errorText } from "@/lib/errors";

interface Block {
  id: number;
  line: string;
  output: string | null;
  problem: string;
}

function Output({ text }: { text: string }) {
  return text.split("\n").map((line, index) => (
    <span key={index} className={line.startsWith("ERR ") ? "text-bad" : undefined}>
      {index > 0 ? "\n" : ""}
      {line}
    </span>
  ));
}

export default function Terminal({ active }: { active: boolean }) {
  const [blocks, setBlocks] = useState<Block[]>([]);
  const [line, setLine] = useState("");
  const history = useRef<string[]>([]);
  const position = useRef(0);
  const queue = useRef<Promise<void>>(Promise.resolve());
  const nextId = useRef(0);
  const input = useRef<HTMLInputElement>(null);
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (active) {
      input.current?.focus();
    }
  }, [active]);

  useEffect(() => {
    const box = scroller.current;
    if (box) {
      box.scrollTop = box.scrollHeight;
    }
  }, [blocks]);

  function update(id: number, change: Partial<Block>) {
    setBlocks((old) => old.map((block) => (block.id === id ? { ...block, ...change } : block)));
  }

  function clear() {
    setBlocks([]);
    input.current?.focus();
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!line.trim()) {
      return;
    }
    const sent = line;
    const id = nextId.current++;
    history.current.push(sent);
    position.current = history.current.length;
    setLine("");
    setBlocks((old) => [...old, { id, line: sent, output: null, problem: "" }]);
    queue.current = queue.current.then(async () => {
      try {
        update(id, { output: (await api.shell(sent)).output });
      } catch (error) {
        update(id, { problem: errorText(error) });
      }
    });
  }

  function keys(event: KeyboardEvent<HTMLInputElement>) {
    if (event.ctrlKey && event.key.toLowerCase() === "l") {
      event.preventDefault();
      clear();
      return;
    }
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") {
      return;
    }
    event.preventDefault();
    const step = event.key === "ArrowUp" ? -1 : 1;
    position.current = Math.min(Math.max(position.current + step, 0), history.current.length);
    setLine(history.current[position.current] ?? "");
  }

  return (
    <div className="flex h-[calc(100svh-7rem)] min-h-80 md:h-[calc(100svh-8rem)] flex-col overflow-hidden rounded-lg border bg-card font-mono text-[13px] leading-5">
      <div
        ref={scroller}
        role="log"
        aria-label="Terminal output"
        className="min-h-0 flex-1 overflow-auto p-3 [scrollbar-color:var(--border)_transparent]"
      >
        {blocks.length === 0 && <p className="font-sans text-muted-foreground">Type help to list commands.</p>}
        {blocks.map((block) => (
          <section key={block.id} className="mb-3 last:mb-0">
            <h3 className="font-medium whitespace-pre-wrap">
              <span className="text-muted-foreground">minios&gt; </span>
              {block.line}
            </h3>
            {block.output !== null && (
              <pre data-output className="font-mono whitespace-pre">
                <Output text={block.output} />
              </pre>
            )}
            {block.output === null && (
              <p className={block.problem ? "text-bad" : "text-muted-foreground"}>{block.problem || "running"}</p>
            )}
          </section>
        ))}
      </div>
      <form onSubmit={submit} className="flex items-center gap-2 border-t bg-muted/40 py-1.5 pr-1.5 pl-3">
        <label htmlFor="terminal-command" className="shrink-0 text-muted-foreground">
          minios&gt;
        </label>
        <input
          id="terminal-command"
          ref={input}
          aria-label="Command"
          value={line}
          onChange={(event) => setLine(event.target.value)}
          onKeyDown={keys}
          autoComplete="off"
          spellCheck={false}
          className="h-8 min-w-0 flex-1 rounded-md border-input bg-background px-2"
        />
        <Tooltip>
          <TooltipTrigger asChild>
            <Button type="button" variant="ghost" size="sm" onClick={clear} className="font-sans">
              <Eraser aria-hidden />
              Clear
            </Button>
          </TooltipTrigger>
          <TooltipContent>
            <Kbd>Ctrl L</Kbd>
          </TooltipContent>
        </Tooltip>
      </form>
    </div>
  );
}
