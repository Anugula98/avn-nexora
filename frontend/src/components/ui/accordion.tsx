import type { ReactNode } from "react";
import { icons } from "./icons";

export interface AccordionItem { id: string | number; title: string; content: ReactNode; open?: boolean }

/** Native details elements: they work before JavaScript loads, and the browser's own search opens them. */
export function Accordion({ items }: { items: AccordionItem[] }) {
  return (
    <div className="divide-y divide-border rounded-lg border border-border bg-surface">
      {items.map((item) => (
        <details key={item.id} open={item.open} className="group">
          <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-4 rounded-lg px-4 py-3 font-semibold [&::-webkit-details-marker]:hidden">
            {item.title}
            <icons.down size={20} aria-hidden="true" className="shrink-0 text-muted-foreground transition-transform group-open:rotate-180" />
          </summary>
          <div className="px-4 pb-4 text-muted-foreground">{item.content}</div>
        </details>
      ))}
    </div>
  );
}
