"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { searchLabelVariants, type VariantChoice } from "@/services/labels";

/** How long typing must pause before the server is asked (milliseconds). */
export const SEARCH_DELAY_MS = 250;

export const describeVariant = (v: VariantChoice) =>
  `${v.sku}: ${v.brand_name} ${v.product_name}, ${v.variant_name}${v.is_active ? "" : " (inactive)"}`;

interface Props {
  id: string;
  label: string;
  value: VariantChoice | null;
  onChange: (variant: VariantChoice | null) => void;
  required?: boolean;
}

/**
 * Search a variant by SKU, name or id and pick it (WAI-ARIA combobox with a listbox popup).
 * Keyboard: arrows move, Enter picks, Escape closes.
 */
export default function VariantPicker({ id, label, value, onChange, required }: Props) {
  const listId = useId();
  const statusId = useId();
  const [query, setQuery] = useState("");
  const [options, setOptions] = useState<VariantChoice[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [state, setState] = useState<"idle" | "loading" | "error">("idle");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const q = query.trim();
    if (!q) return; // cleared in onQuery
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setState("loading");
      searchLabelVariants(q, controller.signal)
        .then((rows) => {
          setOptions(rows);
          setActive(rows.length ? 0 : -1);
          setOpen(true);
          setState("idle");
        })
        .catch(() => {
          if (!controller.signal.aborted) setState("error");
        });
    }, SEARCH_DELAY_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  function onQuery(text: string) {
    setQuery(text);
    if (!text.trim()) {
      setOptions([]);
      setState("idle");
    }
  }

  function pick(v: VariantChoice) {
    onChange(v);
    setQuery("");
    setOptions([]);
    setOpen(false);
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown" && options.length) {
      e.preventDefault();
      setOpen(true);
      setActive((a) => (a + 1) % options.length);
    } else if (e.key === "ArrowUp" && options.length) {
      e.preventDefault();
      setOpen(true);
      setActive((a) => (a <= 0 ? options.length - 1 : a - 1));
    } else if (e.key === "Enter" && open && active >= 0 && options[active]) {
      e.preventDefault(); // pick, do not submit the form
      pick(options[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  if (value) {
    return (
      <div>
        <span className="text-sm font-medium" id={`${id}-label`}>{label}</span>
        <div className="flex min-h-11 items-center gap-2 rounded-md border border-input px-2 text-sm" aria-labelledby={`${id}-label`}>
          <span className="flex-1" data-testid={`${id}-chosen`}>{describeVariant(value)}</span>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-label={`Change ${label.toLowerCase()}`}
            onClick={() => {
              onChange(null);
              setTimeout(() => inputRef.current?.focus(), 0);
            }}
          >
            Change
          </Button>
        </div>
      </div>
    );
  }

  const status =
    state === "loading" ? "Searching…"
    : state === "error" ? "Search failed. Try again."
    : query.trim() && open && options.length === 0 ? "No product matches."
    : "";

  return (
    <div className="relative">
      <Label htmlFor={id}>{label}</Label>
      <Input
        id={id}
        ref={inputRef}
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={open && options.length > 0}
        aria-controls={listId}
        aria-activedescendant={open && active >= 0 ? `${listId}-${active}` : undefined}
        aria-describedby={statusId}
        placeholder="SKU, product name or id"
        autoComplete="off"
        required={required}
        value={query}
        onChange={(e) => onQuery(e.target.value)}
        onKeyDown={onKeyDown}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onFocus={() => options.length && setOpen(true)}
      />
      <p id={statusId} role="status" aria-live="polite" className="min-h-4 text-xs text-muted-foreground">{status}</p>
      {open && options.length > 0 && (
        <ul id={listId} role="listbox" aria-label={label} className="absolute z-10 mt-1 max-h-64 w-full overflow-auto rounded-md border bg-surface shadow">
          {options.map((v, n) => (
            <li
              key={v.id}
              id={`${listId}-${n}`}
              role="option"
              aria-selected={n === active}
              className={`cursor-pointer px-2 py-2 text-sm ${n === active ? "bg-primary/10" : ""}`}
              onMouseDown={(e) => e.preventDefault()}
              onMouseEnter={() => setActive(n)}
              onClick={() => pick(v)}
            >
              {describeVariant(v)}
              {v.barcode && <span className="ml-2 text-xs text-muted-foreground">{v.barcode}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
