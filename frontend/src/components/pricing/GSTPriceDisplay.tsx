import React from "react";
import { TaxPriceDisplay } from "@/components/tax/TaxPriceDisplay";

export function GSTPriceDisplay({
  priceInr,
  gstRate,
  priceIncludesTax = true,
}: {
  priceInr: string;
  gstRate?: string;
  priceIncludesTax?: boolean;
}) {
  return (
    <TaxPriceDisplay priceInr={priceInr} gstRate={gstRate} priceIncludesTax={priceIncludesTax} />
  );
}
