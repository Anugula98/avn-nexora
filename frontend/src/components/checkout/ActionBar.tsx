import type { ReactNode } from "react";

/** The button of a checkout step. On a phone it stays at the bottom of the screen, beside the total. */
export function ActionBar({ label, total, children }: { label: string; total?: string; children: ReactNode }) {
  return (
    <div className="checkout-bar">
      {total && (
        <p className="shrink-0 leading-tight wide:hidden">
          <span className="block text-sm text-muted-foreground">{label}</span>
          <strong className="font-display text-xl tabular-nums">{total}</strong>
        </p>
      )}
      {children}
    </div>
  );
}
