"use client";

import React, { useState } from "react";
import { resolveSkuPriceApi, type ResolvedSKUPrice } from "@/services/pricing";
import { Button } from "@/components/ui/button";
import { PriceBreakdown } from "./PriceBreakdown";

export function BulkOrderCalculator({ sku }: { sku: string }) {
  const [qty, setQty] = useState<number>(5);
  const [resolved, setResolved] = useState<ResolvedSKUPrice | null>(null);
  const [loading, setLoading] = useState(false);

  async function calculate() {
    setLoading(true);
    try {
      const res = await resolveSkuPriceApi({ sku, quantity: Math.max(1, qty) });
      setResolved(res);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-3 rounded-lg border border-border bg-surface p-4">
      <p className="text-sm font-semibold text-foreground">Bulk Order Price Calculator</p>
      <div className="flex flex-wrap items-center gap-2">
        <input
          type="number"
          min={1}
          max={1000}
          value={qty}
          onChange={(e) => setQty(Math.max(1, Number(e.target.value) || 1))}
          aria-label="Bulk quantity"
          className="h-10 w-24 rounded-md border border-border bg-background px-3 text-sm text-foreground"
        />
        <Button type="button" onClick={() => void calculate()} disabled={loading}>
          {loading ? "Calculating..." : "Calculate Bulk Price"}
        </Button>
      </div>
      {resolved && <PriceBreakdown resolved={resolved} />}
    </div>
  );
}
