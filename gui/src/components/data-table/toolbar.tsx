"use client";

import { useState } from "react";
import { Check, Columns3, Copy } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";

interface FilterBoxProps {
  value: string;
  onChange: (value: string) => void;
  shown: number;
  total: number;
}

export function FilterBox({ value, onChange, shown, total }: FilterBoxProps) {
  return (
    <div className="flex items-center gap-2">
      <span aria-live="polite" className="font-mono text-xs text-muted-foreground tabular-nums">
        {value.trim() ? `${shown} of ${total}` : ""}
      </span>
      <Input
        type="search"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder="Filter"
        aria-label="Filter rows"
        className="h-8 w-40"
      />
    </div>
  );
}

export interface ColumnChoice {
  id: string;
  header: string;
  visible: boolean;
}

interface ColumnMenuProps {
  choices: ColumnChoice[];
  onToggle: (id: string, visible: boolean) => void;
}

export function ColumnMenu({ choices, onToggle }: ColumnMenuProps) {
  const shown = choices.filter((choice) => choice.visible).length;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" size="sm">
          <Columns3 />
          Columns
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        {choices.map((choice) => (
          <DropdownMenuCheckboxItem
            key={choice.id}
            checked={choice.visible}
            disabled={choice.visible && shown === 1}
            onCheckedChange={(checked) => onToggle(choice.id, checked === true)}
            onSelect={(event) => event.preventDefault()}
          >
            {choice.header}
          </DropdownMenuCheckboxItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function CopyButton({ csv, rows }: { csv: () => string; rows: number }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(csv());
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
      toast.success(`Copied ${rows} rows`);
    } catch {
      toast.error("Copy failed");
    }
  }

  return (
    <Button variant="outline" size="sm" onClick={copy}>
      {copied ? <Check /> : <Copy />}
      Copy CSV
    </Button>
  );
}
