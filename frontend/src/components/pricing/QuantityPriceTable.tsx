import React from "react";

export interface QuantityTierRow {
  minimum_quantity: number;
  maximum_quantity: number | null;
  unit_price: string;
  discount_percentage?: string;
}

export function QuantityPriceTable({ tiers }: { tiers: QuantityTierRow[] }) {
  if (!tiers.length) return null;
  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <table className="w-full text-left text-xs">
        <thead>
          <tr className="border-b border-border bg-muted">
            <th className="p-2.5 font-semibold">Quantity</th>
            <th className="p-2.5 font-semibold">Unit Price</th>
            <th className="p-2.5 font-semibold">Savings</th>
          </tr>
        </thead>
        <tbody>
          {tiers.map((t) => (
            <tr key={t.minimum_quantity} className="border-b border-border last:border-b-0">
              <td className="p-2.5 font-medium">
                {t.maximum_quantity ? `${t.minimum_quantity}–${t.maximum_quantity}` : `${t.minimum_quantity}+`}
              </td>
              <td className="p-2.5 font-semibold text-foreground">₹{t.unit_price}</td>
              <td className="p-2.5 text-emerald-500">
                {t.discount_percentage ? `${t.discount_percentage}% off` : "Tiered rate"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
