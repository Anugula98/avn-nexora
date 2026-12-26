"use client";

import { cloneElement, useId, useLayoutEffect, type ReactElement } from "react";
import { cn } from "@/lib/utils";
import { Label } from "./label";

interface ControlProps {
  id?: string;
  "aria-describedby"?: string;
  "aria-invalid"?: boolean | "true" | "false";
  value?: unknown;
  onChange?: (event: never) => void;
}

/** A label, one field, and its help or error text, joined for screen readers. */
export function Field({ label, hint, error, className, children }: {
  label: string;
  hint?: string;
  error?: string;
  className?: string;
  children: ReactElement<ControlProps>;
}) {
  const made = useId();
  const id = children.props.id ?? made;
  const note = error || hint;
  // Text typed, or filled in by a password manager, before React was ready: tell the form about it.
  // Otherwise the first redraw would put the empty value back.
  useLayoutEffect(() => {
    const { value, onChange } = children.props;
    const box = document.getElementById(id);
    if (typeof value !== "string" || !onChange) return;
    if (!(box instanceof HTMLInputElement || box instanceof HTMLTextAreaElement || box instanceof HTMLSelectElement)) return;
    if (box.value && box.value !== value) onChange({ target: box, currentTarget: box } as never);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only once, when the page comes alive
  }, []);
  return (
    <div className={cn("min-w-0", className)}>
      <Label htmlFor={id}>{label}</Label>
      {cloneElement(children, {
        id,
        ...(note && { "aria-describedby": `${id}-note` }),
        ...(error && { "aria-invalid": true }),
      })}
      {note && (
        <p id={`${id}-note`} className={cn("mt-1 text-sm", error ? "text-danger" : "text-muted-foreground")}>{note}</p>
      )}
    </div>
  );
}
