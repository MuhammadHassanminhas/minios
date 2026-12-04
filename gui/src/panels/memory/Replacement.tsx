"use client";

import { useEffect, useId, useMemo, useState, type FormEvent } from "react";
import { Pause, Play, RotateCcw, StepForward } from "lucide-react";
import { ErrorText, Field, RunButton, Section } from "@/components/kit/kit";
import { useRun } from "@/components/kit/run";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, type PageReplacement } from "@/lib/api";
import FaultChart from "./FaultChart";
import Grid from "./Grid";
import { number, words } from "./parse";

const ALGORITHMS = ["fifo", "lru", "opt"];

interface Run {
  refs: (number | string)[];
  results: PageReplacement["results"];
}

export default function Replacement() {
  const [frames, setFrames] = useState("3");
  const [text, setText] = useState("7 0 1 2 0 3 0 4 2 3 0 3 2 1 2 0 1 7 0 1");
  const [chosen, setChosen] = useState(ALGORITHMS);
  const [result, setResult] = useState<Run | null>(null);
  const [cursor, setCursor] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const { busy, error, run } = useRun();
  const id = useId();
  const last = result ? result.refs.length - 1 : 0;
  const counts = useMemo(() => (result ? result.results.map(({ algo, faults }) => ({ algo, faults })) : []), [result]);

  useEffect(() => {
    if (!playing) {
      return;
    }
    if (cursor !== null && cursor >= last) {
      setPlaying(false);
      return;
    }
    const timer = setTimeout(() => setCursor((old) => (old === null ? 0 : old + 1)), 600);
    return () => clearTimeout(timer);
  }, [playing, cursor, last]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setResult(null);
    setPlaying(false);
    setCursor(null);
    const refs = words(text);
    const algos = ALGORITHMS.filter((algo) => chosen.includes(algo));
    const reply = await run(() => api.pagerep({ algos, frames: number(frames), refs }));
    if (reply) {
      setResult({ refs, results: reply.results });
    }
  }

  function step() {
    setPlaying(false);
    setCursor((old) => (old === null || old >= last ? 0 : old + 1));
  }

  function play() {
    if (playing) {
      setPlaying(false);
      return;
    }
    if (cursor === null || cursor >= last) {
      setCursor(0);
    }
    setPlaying(true);
  }

  return (
    <Section title="Page replacement">
      <form name="pagerep" onSubmit={submit} className="flex flex-wrap items-end gap-2">
        <Field label="Frames" htmlFor={`${id}-frames`}>
          <Input id={`${id}-frames`} name="frames" value={frames} onChange={(e) => setFrames(e.target.value)} className="h-8 w-20 font-mono tabular-nums" />
        </Field>
        <Field label="References" htmlFor={`${id}-refs`} className="min-w-48 flex-1">
          <Input id={`${id}-refs`} name="references" value={text} onChange={(e) => setText(e.target.value)} className="h-8 font-mono tabular-nums" />
        </Field>
        <fieldset className="flex h-8 items-center gap-3">
          <legend className="sr-only">Algorithms</legend>
          {ALGORITHMS.map((algo) => (
            <label key={algo} className="flex items-center gap-1.5 font-mono">
              <input
                type="checkbox"
                name={algo}
                checked={chosen.includes(algo)}
                onChange={() => setChosen((old) => (old.includes(algo) ? old.filter((name) => name !== algo) : [...old, algo]))}
                className="size-4"
              />
              {algo}
            </label>
          ))}
        </fieldset>
        <RunButton type="submit" busy={busy} shortcut="Enter">
          Run
        </RunButton>
      </form>
      <ErrorText text={error} className="mt-2" />
      {result && (
        <div className="mt-3 flex flex-col gap-4">
          <div className="grid items-center gap-3 md:grid-cols-[auto_minmax(0,320px)]">
            <div className="flex flex-wrap items-center gap-1.5">
              <Button type="button" variant="outline" size="sm" onClick={step}>
                <StepForward aria-hidden />
                Step
              </Button>
              <Button type="button" variant="outline" size="sm" onClick={play}>
                {playing ? <Pause aria-hidden /> : <Play aria-hidden />}
                {playing ? "Pause" : "Play"}
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={cursor === null}
                onClick={() => {
                  setPlaying(false);
                  setCursor(null);
                }}
              >
                <RotateCcw aria-hidden />
                All
              </Button>
              <span aria-live="polite" className="ml-1 font-mono text-xs text-muted-foreground tabular-nums">
                {cursor === null ? "" : `${cursor + 1}/${result.refs.length}`}
              </span>
            </div>
            <FaultChart counts={counts} />
          </div>
          {result.results.map((item) => (
            <Grid key={item.algo} result={item} refs={result.refs} cursor={cursor} />
          ))}
        </div>
      )}
    </Section>
  );
}
