"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";
import { icons } from "./icons";

const buttonClass = "grid size-11 shrink-0 place-items-center rounded-md hover:bg-muted disabled:opacity-40";

/**
 * Minus, a number box, plus. A typed number is reported once, on Enter or when the customer
 * leaves the box, and is kept between `min` and `max`.
 */
export function QuantityStepper({ label, value, onChange, min = 1, max, disabled = false, className }: {
  /** Says what is counted, such as "Quantity for PLA+ Filament, Black". */
  label: string;
  value: number;
  onChange: (quantity: number) => void;
  min?: number;
  max?: number;
  disabled?: boolean;
  className?: string;
}) {
  const [typed, setTyped] = useState<string | null>(null);

  function change(next: number) {
    setTyped(null);
    const allowed = Math.max(min, Math.min(max ?? Infinity, next));
    if (allowed !== value) onChange(allowed);
  }
  function finishTyping() {
    if (typed) change(Number(typed));
    else setTyped(null);
  }

  return (
    <div role="group" aria-label={label} className={cn("inline-flex w-fit items-center rounded-md border border-input bg-surface", className)}>
      <button
        type="button" className={buttonClass} aria-label="Decrease quantity"
        disabled={disabled || value <= min} onClick={() => change(value - 1)}
      >
        <icons.minus size={16} aria-hidden="true" />
      </button>
      <input
        type="text" inputMode="numeric" maxLength={5} aria-label={label} disabled={disabled}
        value={typed ?? value}
        onChange={(event) => setTyped(event.target.value.replace(/\D/g, ""))}
        onBlur={finishTyping}
        onKeyDown={(event) => {
          if (event.key !== "Enter") return;
          event.preventDefault(); // Enter sets the quantity; it does not send the form around it.
          finishTyping();
        }}
        className="h-11 w-12 bg-transparent text-center text-base font-semibold tabular-nums"
      />
      <button
        type="button" className={buttonClass} aria-label="Increase quantity"
        disabled={disabled || (max !== undefined && value >= max)} onClick={() => change(value + 1)}
      >
        <icons.plus size={16} aria-hidden="true" />
      </button>
    </div>
  );
}
