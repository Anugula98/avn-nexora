"use client";

import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { cn } from "@/lib/utils";

export interface TabItem { id: string; label: string; content: ReactNode }

/** Arrow keys, Home and End move between the tabs. Every panel stays in the page, hidden or not. */
export function Tabs({ label, items }: { label: string; items: TabItem[] }) {
  const base = useId();
  const [selected, setSelected] = useState(items[0]?.id);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const current = items.some((item) => item.id === selected) ? selected : items[0]?.id;

  function move(event: KeyboardEvent, index: number) {
    const next = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: items.length - 1 }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    const target = (next + items.length) % items.length;
    setSelected(items[target].id);
    buttons.current[target]?.focus();
  }

  return (
    <div>
      <div role="tablist" aria-label={label} className="flex overflow-x-auto border-b border-border">
        {items.map((item, index) => (
          <button
            key={item.id} type="button" role="tab" id={`${base}-${item.id}`}
            ref={(element) => { buttons.current[index] = element; }}
            aria-selected={item.id === current} aria-controls={`${base}-${item.id}-panel`}
            tabIndex={item.id === current ? 0 : -1}
            onClick={() => setSelected(item.id)} onKeyDown={(event) => move(event, index)}
            className={cn(
              "min-h-11 shrink-0 border-b-2 px-4 text-sm font-semibold",
              item.id === current ? "border-primary text-foreground" : "border-transparent text-muted-foreground hover:text-foreground",
            )}
          >
            {item.label}
          </button>
        ))}
      </div>
      {items.map((item) => (
        <div
          key={item.id} role="tabpanel" id={`${base}-${item.id}-panel`} aria-labelledby={`${base}-${item.id}`}
          hidden={item.id !== current} tabIndex={0} className="pt-5"
        >
          {item.content}
        </div>
      ))}
    </div>
  );
}
