import { useId, useState, type FormEvent } from "react";
import { Field, RunButton } from "@/components/kit/kit";
import { Input } from "@/components/ui/input";
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";

export function values(line: string) {
  const words = line.split(/[\s,]+/).filter(Boolean);
  return words.map((word) => (/^\d+$/.test(word) ? Number(word) : word)) as number[];
}

function rows(text: string) {
  return text.split("\n").map(values).filter((row) => row.length > 0);
}

export type Source = { path: string } | { available: number[]; allocation: number[][]; other: number[][] };

interface SourceFormProps {
  name: string;
  file: string;
  other: string;
  button: string;
  busy: boolean;
  onRun: (source: Source) => void;
}

const BOX = "flex flex-wrap items-end gap-2 rounded-lg border bg-card p-3";

export function SourceForm({ name, file, other, button, busy, onRun }: SourceFormProps) {
  const id = useId();
  const [mode, setMode] = useState("file");
  const [path, setPath] = useState(file);
  const [texts, setTexts] = useState({ available: "", allocation: "", other: "" });

  function submit(event: FormEvent) {
    event.preventDefault();
    onRun(
      mode === "file"
        ? { path }
        : { available: values(texts.available), allocation: rows(texts.allocation), other: rows(texts.other) },
    );
  }

  return (
    <form name={name} onSubmit={submit} className={BOX}>
      <Field label="Source" htmlFor={`${id}-mode`}>
        <NativeSelect id={`${id}-mode`} name="mode" size="sm" value={mode} onChange={(event) => setMode(event.target.value)}>
          <NativeSelectOption value="file">file</NativeSelectOption>
          <NativeSelectOption value="matrix">matrices</NativeSelectOption>
        </NativeSelect>
      </Field>
      {mode === "file" ? (
        <Field label="Path" htmlFor={`${id}-path`} className="w-64 max-w-full">
          <Input
            id={`${id}-path`}
            name="path"
            value={path}
            onChange={(event) => setPath(event.target.value)}
            className="h-8 font-mono"
          />
        </Field>
      ) : (
        (["available", "allocation", "other"] as const).map((key) => (
          <Field key={key} label={key === "other" ? other : key} htmlFor={`${id}-${key}`} className="w-36">
            <Textarea
              id={`${id}-${key}`}
              name={key}
              rows={key === "available" ? 1 : 5}
              value={texts[key]}
              onChange={(event) => setTexts({ ...texts, [key]: event.target.value })}
              onKeyDown={(event) => {
                if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
                  event.currentTarget.form?.requestSubmit();
                }
              }}
              className="min-h-8 font-mono"
            />
          </Field>
        ))
      )}
      <RunButton type="submit" busy={busy} shortcut={mode === "file" ? "Enter" : "Ctrl+Enter"}>
        {button}
      </RunButton>
    </form>
  );
}
