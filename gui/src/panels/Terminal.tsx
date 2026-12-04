import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, ApiError } from "@/lib/api";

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
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (active) {
      input.current?.focus();
    }
  }, [active]);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [blocks]);

  function update(id: number, change: Partial<Block>) {
    setBlocks((old) => old.map((block) => (block.id === id ? { ...block, ...change } : block)));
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
        update(id, { problem: error instanceof ApiError ? `ERR ${error.code}: ${error.message}` : "not connected" });
      }
    });
  }

  function recall(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") {
      return;
    }
    event.preventDefault();
    const step = event.key === "ArrowUp" ? -1 : 1;
    position.current = Math.min(Math.max(position.current + step, 0), history.current.length);
    setLine(history.current[position.current] ?? "");
  }

  return (
    <div className="mt-4 flex flex-col gap-3">
      <div role="log" aria-label="Terminal output" className="max-h-[60vh] overflow-auto rounded border border-line p-3 [scrollbar-color:var(--line)_var(--page)]">
        {blocks.length === 0 && <p className="text-sm text-muted-foreground">Type a command, for example help.</p>}
        {blocks.map((block) => (
          <section key={block.id} className="mb-3 font-mono text-sm">
            <h3 className="font-semibold whitespace-pre-wrap">minios&gt; {block.line}</h3>
            {block.output !== null && (
              <pre data-output>
                <Output text={block.output} />
              </pre>
            )}
            {block.output === null && (
              <p className={block.problem ? "text-bad" : "text-muted-foreground"}>{block.problem || "running"}</p>
            )}
          </section>
        ))}
        <div ref={end} />
      </div>
      <form onSubmit={submit} className="flex gap-2">
        <input
          ref={input}
          aria-label="Command"
          value={line}
          onChange={(event) => setLine(event.target.value)}
          onKeyDown={recall}
          autoComplete="off"
          spellCheck={false}
          className="min-w-0 flex-1 rounded border border-line bg-page px-3 py-1 font-mono text-sm"
        />
        <button type="button" onClick={() => setBlocks([])} className="rounded border border-line px-3 py-1 text-sm">
          Clear
        </button>
      </form>
    </div>
  );
}
