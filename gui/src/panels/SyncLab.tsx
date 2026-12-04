"use client";

import { useEffect, useId, useMemo, useRef, useState, type FormEvent } from "react";
import { Pause, Play } from "lucide-react";
import { ErrorText, Field, RunButton, Section } from "@/components/kit/kit";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Spinner } from "@/components/ui/spinner";
import { api, type SyncEvent, type SyncSummary } from "@/lib/api";
import { announce, errorText } from "@/lib/errors";
import { cn } from "@/lib/utils";

const PROBLEMS = ["race", "bounded-buffer", "philosophers", "readers-writers"];

type Phase = "idle" | "running" | "done" | "stopped" | "failed";

function Row({ entry, hidden }: { entry: SyncEvent; hidden: boolean }) {
  const line = entry.line;
  const time = line.indexOf("] ") + 2;
  const kind = time + entry.thread.length + 1;
  const rest = kind + entry.kind.length;
  const split = time > 1 && line.startsWith(`${entry.thread} ${entry.kind}`, time);
  return (
    <li data-event={entry.kind} hidden={hidden} className="px-3 whitespace-pre hover:bg-muted">
      {split ? (
        <>
          <span className="text-muted-foreground">{line.slice(0, time)}</span>
          {line.slice(time, kind)}
          <span className="font-semibold">{line.slice(kind, rest)}</span>
          {line.slice(rest)}
        </>
      ) : (
        line
      )}
    </li>
  );
}

function State({ phase, summary }: { phase: Phase; summary: string }) {
  if (phase === "running") {
    return (
      <Badge variant="outline">
        <Spinner className="size-3" aria-hidden />
        running
      </Badge>
    );
  }
  if (phase === "done") {
    const word = summary.startsWith("DEADLOCK") ? "deadlock" : summary.startsWith("ERR ") ? "failed" : "done";
    return (
      <Badge variant="outline" className={word === "done" ? "border-good text-good" : "border-bad text-bad"}>
        {word}
      </Badge>
    );
  }
  if (phase === "failed") {
    return (
      <Badge variant="outline" className="border-bad text-bad">
        failed
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className="text-muted-foreground">
      {phase}
    </Badge>
  );
}

export default function SyncLab({ active }: { active: boolean }) {
  const [problem, setProblem] = useState("race");
  const [threads, setThreads] = useState("");
  const [seconds, setSeconds] = useState("");
  const [deadlock, setDeadlock] = useState(false);
  const [events, setEvents] = useState<SyncEvent[]>([]);
  const [summary, setSummary] = useState("");
  const [failure, setFailure] = useState("");
  const [phase, setPhase] = useState<Phase>("idle");
  const [thread, setThread] = useState("all");
  const [follow, setFollow] = useState(true);
  const source = useRef<EventSource | null>(null);
  const attempt = useRef(0);
  const scroller = useRef<HTMLOListElement>(null);
  const id = useId();
  const running = phase === "running";

  const threadNames = useMemo(
    () => [...new Set(events.map((entry) => entry.thread))].sort((a, b) => a.localeCompare(b, undefined, { numeric: true })),
    [events],
  );
  const shown = thread === "all" ? events.length : events.filter((entry) => entry.thread === thread).length;

  function stop(next: Phase) {
    attempt.current += 1;
    source.current?.close();
    source.current = null;
    setPhase((old) => (old === "running" ? next : old));
  }

  useEffect(() => {
    if (!active) {
      stop("stopped");
    }
  }, [active]);

  useEffect(() => () => source.current?.close(), []);

  useEffect(() => {
    const box = scroller.current;
    if (follow && box) {
      box.scrollTop = box.scrollHeight;
    }
  }, [events, follow, thread]);

  function fail(text: string) {
    setFailure(text);
    announce(text);
  }

  function watch(runId: string) {
    const stream = api.syncStream(runId);
    source.current = stream;
    stream.addEventListener("log", (message) => {
      const event: SyncEvent = JSON.parse(message.data);
      setEvents((old) => [...old, event]);
    });
    stream.addEventListener("done", (message) => {
      const done: SyncSummary = JSON.parse(message.data);
      setSummary(done.text);
      stop("done");
    });
    stream.onerror = () => {
      fail("not connected");
      stop("failed");
    };
  }

  async function start(event: FormEvent) {
    event.preventDefault();
    stop("stopped");
    const mine = attempt.current;
    setEvents([]);
    setSummary("");
    setFailure("");
    setThread("all");
    setPhase("running");
    const timed = problem !== "race";
    try {
      const { run_id } = await api.syncStart(problem, {
        threads: timed && threads.trim() ? threads.trim() : null,
        seconds: timed && seconds.trim() ? seconds.trim() : null,
        deadlock: problem === "philosophers" && deadlock,
      });
      if (mine === attempt.current) {
        watch(run_id);
      }
    } catch (error) {
      fail(errorText(error));
      setPhase("failed");
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <Section>
        <form onSubmit={start} className="flex flex-wrap items-end gap-3">
          <Field label="Problem" htmlFor={`${id}-problem`}>
            <NativeSelect
              id={`${id}-problem`}
              name="problem"
              size="sm"
              value={problem}
              onChange={(event) => setProblem(event.target.value)}
              className="font-mono"
            >
              {PROBLEMS.map((name) => (
                <NativeSelectOption key={name} value={name}>
                  {name}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          </Field>
          {problem !== "race" && (
            <>
              <Field label="Threads" htmlFor={`${id}-threads`}>
                <Input
                  id={`${id}-threads`}
                  name="threads"
                  inputMode="numeric"
                  placeholder="default"
                  value={threads}
                  onChange={(event) => setThreads(event.target.value)}
                  className="h-8 w-24 font-mono tabular-nums"
                />
              </Field>
              <Field label="Seconds" htmlFor={`${id}-seconds`}>
                <Input
                  id={`${id}-seconds`}
                  name="seconds"
                  inputMode="numeric"
                  placeholder="default"
                  value={seconds}
                  onChange={(event) => setSeconds(event.target.value)}
                  className="h-8 w-24 font-mono tabular-nums"
                />
              </Field>
            </>
          )}
          {problem === "philosophers" && (
            <label className="flex h-8 items-center gap-2">
              <input
                type="checkbox"
                name="deadlock"
                checked={deadlock}
                onChange={(event) => setDeadlock(event.target.checked)}
                className="size-4"
              />
              Deadlock
            </label>
          )}
          <RunButton type="submit" busy={running} shortcut="Enter">
            Start
          </RunButton>
          <div role="status" className="flex h-8 items-center">
            <State phase={phase} summary={summary} />
          </div>
        </form>
        <ErrorText text={failure} className="mt-2" />
      </Section>
      {summary && (
        <pre
          data-summary={summary}
          className={cn(
            "overflow-x-auto rounded-lg border bg-muted/50 p-3 font-mono text-sm",
            summary.startsWith("ERR ") || summary.startsWith("DEADLOCK") ? "border-bad text-bad" : "",
          )}
        >
          {summary}
        </pre>
      )}
      {events.length > 0 && (
        <Section
          flush
          title={
            <span className="font-mono tabular-nums">
              {shown === events.length ? events.length : `${shown}/${events.length}`} rows
            </span>
          }
          actions={
            <>
              <NativeSelect
                aria-label="Thread"
                name="thread"
                size="sm"
                value={thread}
                onChange={(event) => setThread(event.target.value)}
                className="font-mono"
              >
                <NativeSelectOption value="all">all threads</NativeSelectOption>
                {threadNames.map((name) => (
                  <NativeSelectOption key={name} value={name}>
                    {name}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setFollow((old) => !old)}
              >
                {follow ? <Pause aria-hidden /> : <Play aria-hidden />}
                {follow ? "Pause" : "Resume"}
              </Button>
            </>
          }
        >
          <ol
            ref={scroller}
            aria-label="Sync log"
            className="max-h-[60vh] overflow-auto py-2 font-mono text-[13px] leading-5 [scrollbar-color:var(--border)_transparent]"
          >
            {events.map((entry, index) => (
              <Row key={index} entry={entry} hidden={thread !== "all" && entry.thread !== thread} />
            ))}
          </ol>
        </Section>
      )}
    </div>
  );
}
