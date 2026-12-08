import React from "react";

export function TaxPriceDisplay({
  priceInr,
  gstRate,
  priceIncludesTax = true,
}: {
  priceInr: string;
  gstRate?: string;
  priceIncludesTax?: boolean;
}) {
  return (
    <div className="inline-flex flex-wrap items-baseline gap-2">
      <span className="text-lg font-bold text-foreground">₹{priceInr}</span>
      <span className="text-xs text-muted-foreground">
        {priceIncludesTax ? "Incl. of all taxes" : "Excl. GST"}
        {gstRate ? ` (${gstRate}% GST)` : ""}
      </span>
    </div>
  );
}
