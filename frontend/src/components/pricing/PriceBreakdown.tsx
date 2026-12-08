import React from "react";
import type { ResolvedSKUPrice } from "@/services/pricing";
import { GSTBreakdown } from "@/components/tax/GSTBreakdown";

export function PriceBreakdown({ resolved }: { resolved: ResolvedSKUPrice }) {
  return (
    <div className="space-y-2 rounded-lg border border-border bg-surface p-3 text-xs">
      <div className="flex justify-between">
        <span className="text-muted-foreground">Unit Price ({resolved.currency})</span>
        <span className="font-semibold text-foreground">₹{resolved.unit_price}</span>
      </div>
      <div className="flex justify-between">
        <span className="text-muted-foreground">Quantity</span>
        <span className="font-medium">{resolved.quantity}</span>
      </div>
      <div className="flex justify-between font-semibold">
        <span>Line Gross</span>
        <span>₹{resolved.line_gross}</span>
      </div>
      {resolved.gst_breakdown && <GSTBreakdown breakdown={resolved.gst_breakdown} />}
    </div>
  );
}
