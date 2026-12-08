import React from "react";
import { DiscountBadge } from "./DiscountBadge";

export function ProductPrice({
  sellingPrice,
  mrp,
  discountPercent,
  currencySymbol = "₹",
  priceIncludesTax = true,
}: {
  sellingPrice: string;
  mrp?: string | null;
  discountPercent?: string;
  currencySymbol?: string;
  priceIncludesTax?: boolean;
}) {
  return (
    <div className="flex flex-wrap items-baseline gap-2">
      <span className="text-2xl font-bold text-foreground">
        {currencySymbol}
        {sellingPrice}
      </span>
      {mrp && Number(mrp) > Number(sellingPrice) && (
        <span className="text-sm text-muted-foreground line-through">
          {currencySymbol}
          {mrp}
        </span>
      )}
      {discountPercent && <DiscountBadge discountPercent={discountPercent} />}
      <span className="text-xs text-muted-foreground">
        {priceIncludesTax ? "Incl. of all taxes" : "Excl. GST"}
      </span>
    </div>
  );
}
