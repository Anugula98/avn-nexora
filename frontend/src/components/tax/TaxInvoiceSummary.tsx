import React from "react";

export function TaxInvoiceSummary({
  invoiceNumber,
  placeOfSupply,
  buyerGstin,
  cgstInr,
  sgstInr,
  igstInr,
  totalInr,
}: {
  invoiceNumber: string;
  placeOfSupply: string;
  buyerGstin?: string;
  cgstInr: string;
  sgstInr: string;
  igstInr: string;
  totalInr: string;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4 text-sm space-y-2">
      <div className="flex items-center justify-between">
        <span className="font-bold text-foreground">{invoiceNumber}</span>
        <span className="text-xs text-muted-foreground">Place of Supply: {placeOfSupply}</span>
      </div>
      {buyerGstin && (
        <p className="text-xs text-muted-foreground">
          Buyer GSTIN: <span className="font-mono text-foreground">{buyerGstin}</span>
        </p>
      )}
      <div className="grid grid-cols-3 gap-2 pt-1 text-xs">
        <div>CGST: ₹{cgstInr}</div>
        <div>SGST/UTGST: ₹{sgstInr}</div>
        <div>IGST: ₹{igstInr}</div>
      </div>
      <p className="pt-1 text-sm font-bold text-primary">Invoice Total: ₹{totalInr}</p>
    </div>
  );
}
