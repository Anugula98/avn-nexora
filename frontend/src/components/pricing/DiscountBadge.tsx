import React from "react";

export function DiscountBadge({ discountPercent }: { discountPercent: string | number }) {
  const pct = Number(discountPercent);
  if (!Number.isFinite(pct) || pct <= 0) return null;
  return (
    <span className="inline-flex items-center rounded-full bg-emerald-500/15 px-2 py-0.5 text-xs font-semibold text-emerald-500">
      {Math.round(pct)}% OFF
    </span>
  );
}
