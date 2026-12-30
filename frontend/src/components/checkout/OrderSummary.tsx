"use client";

import { useId, useState, type ReactNode } from "react";
import { formatPrice } from "@/lib/price";
import { cn } from "@/lib/utils";
import { Lines, type SummaryLine } from "./lines";

export interface Totals {
  subtotal_inr: string;
  discount_inr: string;
  cgst_inr?: string;
  sgst_inr?: string;
  igst_inr?: string;
  tax_inr: string;
  shipping_inr: string;
  total_inr: string;
}

export function Row({ label, value, className }: { label: string; value: string; className?: string }) {
  return (
    <div className={cn("flex items-baseline justify-between gap-4", className)}>
      <span>{label}</span>
      <span className="tabular-nums">{value}</span>
    </div>
  );
}

/** What the order costs. Without `totals`, before the address is known, only the products count. */
export function TotalRows({ subtotal, totals }: { subtotal: string; totals?: Totals | null }) {
  const more = (amount?: string) => Number(amount) > 0;
  const before = totals && more(totals.tax_inr) ? " before GST" : "";
  return (
    <div className="space-y-2 border-t border-border pt-4">
      <Row label={`Subtotal${before}`} value={formatPrice(totals?.subtotal_inr ?? subtotal)} />
      {totals && more(totals.discount_inr) && <Row label="Discount" value={`-${formatPrice(totals.discount_inr)}`} className="text-success" />}
      {totals ? <Row label={`Delivery${before}`} value={Number(totals.shipping_inr) ? formatPrice(totals.shipping_inr) : "Free"} /> : (
        <div className="flex justify-between gap-4"><span>Delivery</span><span className="text-muted-foreground">After your PIN code</span></div>
      )}
      {totals && (more(totals.cgst_inr) || more(totals.sgst_inr) ? (
        <>
          <Row label="CGST" value={formatPrice(totals.cgst_inr!)} className="text-muted-foreground" />
          <Row label="SGST" value={formatPrice(totals.sgst_inr!)} className="text-muted-foreground" />
        </>
      ) : more(totals.igst_inr) ? <Row label="IGST" value={formatPrice(totals.igst_inr!)} className="text-muted-foreground" />
        : more(totals.tax_inr) && <Row label="GST" value={formatPrice(totals.tax_inr)} className="text-muted-foreground" />)}
    </div>
  );
}

export function TotalLine({ label, value }: { label: string; value: string }) {
  return (
    <p className="flex items-baseline justify-between gap-4 border-t border-border pt-4 font-semibold">
      <span>{label}</span>
      <strong className="font-display text-3xl tabular-nums">{value}</strong>
    </p>
  );
}

/** The products and the total beside every step. On a phone it is folded up above the step. */
export function OrderSummary({ lines, subtotal, totals, totalLabel, children }: {
  lines: SummaryLine[];
  subtotal: string;
  totals?: Totals | null;
  totalLabel: string;
  /** The coupon box. */
  children?: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const panel = useId();
  const count = lines.reduce((sum, line) => sum + line.quantity, 0);
  return (
    <aside aria-label="Your order" className="checkout-card order-first wide:order-none wide:sticky wide:top-6">
      <button
        type="button" aria-expanded={open} aria-controls={panel} onClick={() => setOpen(!open)}
        className="flex min-h-14 w-full items-center justify-between gap-3 px-4 py-2 text-left font-semibold wide:hidden"
      >
        <span>Your order{count > 0 && `, ${count} ${count === 1 ? "item" : "items"}`}</span>
        <span className="text-primary">{open ? "Hide" : "Show"}</span>
      </button>
      <div id={panel} className={cn("space-y-4 px-4 pb-5 pt-1 wide:block wide:p-6", !open && "hidden")}>
        <h2 className="hidden text-xl font-bold wide:block">Your order</h2>
        <Lines lines={lines} />
        {children}
        <TotalRows subtotal={subtotal} totals={totals} />
        <TotalLine label={totalLabel} value={formatPrice(totals?.total_inr ?? subtotal)} />
      </div>
    </aside>
  );
}
