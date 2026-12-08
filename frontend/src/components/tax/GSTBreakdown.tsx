import React from "react";
import type { GSTEstimateResult } from "@/services/tax";

export function GSTBreakdown({ breakdown }: { breakdown: GSTEstimateResult }) {
  const isIntra = breakdown.supply_type === "intra_state";
  return (
    <dl className="space-y-1.5 rounded-lg border border-border bg-surface p-3 text-xs">
      <div className="flex justify-between">
        <dt className="text-muted-foreground">Taxable Value</dt>
        <dd className="font-medium text-foreground">₹{breakdown.taxable_amount_inr}</dd>
      </div>
      {isIntra ? (
        <>
          <div className="flex justify-between">
            <dt className="text-muted-foreground">CGST</dt>
            <dd className="font-medium text-foreground">₹{breakdown.cgst_inr}</dd>
          </div>
          {Number(breakdown.utgst_inr) > 0 ? (
            <div className="flex justify-between">
              <dt className="text-muted-foreground">UTGST</dt>
              <dd className="font-medium text-foreground">₹{breakdown.utgst_inr}</dd>
            </div>
          ) : (
            <div className="flex justify-between">
              <dt className="text-muted-foreground">SGST</dt>
              <dd className="font-medium text-foreground">₹{breakdown.sgst_inr}</dd>
            </div>
          )}
        </>
      ) : (
        <div className="flex justify-between">
          <dt className="text-muted-foreground">IGST</dt>
          <dd className="font-medium text-foreground">₹{breakdown.igst_inr}</dd>
        </div>
      )}
      {Number(breakdown.cess_inr) > 0 && (
        <div className="flex justify-between">
          <dt className="text-muted-foreground">Cess</dt>
          <dd className="font-medium text-foreground">₹{breakdown.cess_inr}</dd>
        </div>
      )}
      <div className="flex justify-between border-t border-border pt-1.5 font-semibold">
        <dt>Total GST ({breakdown.gst_rate}%)</dt>
        <dd>₹{breakdown.total_tax_inr}</dd>
      </div>
      <div className="flex justify-between text-sm font-bold text-primary">
        <dt>Final Total</dt>
        <dd>₹{breakdown.final_total_inr}</dd>
      </div>
    </dl>
  );
}
