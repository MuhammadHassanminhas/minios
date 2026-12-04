"use client";

import type { ComponentProps, ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Spinner } from "@/components/ui/spinner";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

interface SectionProps extends Omit<ComponentProps<"section">, "title"> {
  title?: ReactNode;
  actions?: ReactNode;
  flush?: boolean;
}

export function Section({ title, actions, flush, className, children, ...props }: SectionProps) {
  return (
    <section className={cn("min-w-0 rounded-lg border bg-card", className)} {...props}>
      {title || actions ? (
        <div className="flex min-h-10 flex-wrap items-center gap-2 border-b px-3 py-1.5">
          {title ? <h2 className="text-sm font-medium">{title}</h2> : null}
          {actions ? <div className="ml-auto flex flex-wrap items-center gap-1.5">{actions}</div> : null}
        </div>
      ) : null}
      <div className={flush ? "min-w-0" : "min-w-0 p-3"}>{children}</div>
    </section>
  );
}

interface FieldProps {
  label: ReactNode;
  htmlFor: string;
  children: ReactNode;
  className?: string;
}

export function Field({ label, htmlFor, children, className }: FieldProps) {
  return (
    <div className={cn("grid min-w-0 gap-1.5", className)}>
      <Label htmlFor={htmlFor} className="text-xs font-normal text-muted-foreground">
        {label}
      </Label>
      {children}
    </div>
  );
}

interface RunButtonProps extends ComponentProps<typeof Button> {
  busy?: boolean;
  shortcut?: string;
}

export function RunButton({ busy, shortcut, disabled, children, ...props }: RunButtonProps) {
  const button = (
    <Button size="sm" {...props} disabled={disabled || busy} aria-busy={busy || undefined}>
      {busy ? <Spinner /> : null}
      {children}
    </Button>
  );
  if (!shortcut) {
    return button;
  }
  return (
    <Tooltip>
      <TooltipTrigger asChild>{button}</TooltipTrigger>
      <TooltipContent>{shortcut}</TooltipContent>
    </Tooltip>
  );
}

export function ErrorText({ text, className }: { text: string; className?: string }) {
  if (!text) {
    return null;
  }
  return (
    <p role="alert" className={cn("font-mono text-xs break-words text-bad", className)}>
      {text}
    </p>
  );
}

interface StatProps extends ComponentProps<"div"> {
  label: ReactNode;
  value: ReactNode;
}

export function Stat({ label, value, className, ...props }: StatProps) {
  return (
    <div className={cn("min-w-0", className)} {...props}>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="font-mono text-base tabular-nums">{value}</dd>
    </div>
  );
}

export function Empty({ text, action }: { text: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-start gap-2 py-6 text-muted-foreground">
      <p>{text}</p>
      {action}
    </div>
  );
}
