"use client";

import { useId, type ReactNode } from "react";

interface Choice { id: number; label: string; note?: string }

/** A named row of choices. The name is read out before the first of them. */
export function OptionGroup({ name, value, children }: { name: string; value?: string; children: ReactNode }) {
  const id = useId();
  return (
    <div role="group" aria-labelledby={id}>
      <p className="pg-option-name">
        <span id={id}>{name}</span>
        {value && <span className="font-normal text-muted-foreground">: {value}</span>}
      </p>
      {children}
    </div>
  );
}

export function Chips({ items, selected, onSelect }: { items: Choice[]; selected: number; onSelect: (id: number) => void }) {
  return (
    <div className="pg-chips" data-four={items.length % 4 === 0 && items.every((item) => item.label.length < 7) ? "" : undefined}>
      {items.map((item) => (
        <button key={item.id} type="button" className="pg-chip" aria-pressed={item.id === selected} onClick={() => onSelect(item.id)}>
          {item.label}
          {item.note && <small>{item.note}</small>}
        </button>
      ))}
    </div>
  );
}
