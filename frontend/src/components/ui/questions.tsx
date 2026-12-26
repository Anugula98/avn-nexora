import type { ReactNode } from "react";
import { icons } from "./icons";

export interface Question { id: string | number; title: string; answer: ReactNode }

/** Questions that open one by one. The first is open, unless `closed` is set. */
export function Questions({ items, closed = false }: { items: Question[]; closed?: boolean }) {
  return (
    <div className="pg-questions">
      {items.map((item, index) => (
        <details key={item.id} open={!closed && index === 0}>
          <summary>{item.title}<icons.plus size={20} aria-hidden="true" /></summary>
          <div>{item.answer}</div>
        </details>
      ))}
    </div>
  );
}
