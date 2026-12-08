import React from "react";
import Link from "next/link";

export function CustomPrintQuotation({
  quoteTitle = "Custom 3D Printing Quotation",
  description = "Upload STL/3MF files for FDM or Resin quotation with manual engineering review.",
}: {
  quoteTitle?: string;
  description?: string;
}) {
  return (
    <div className="rounded-lg border border-border bg-surface p-4 space-y-2">
      <p className="text-sm font-bold text-foreground">{quoteTitle}</p>
      <p className="text-xs text-muted-foreground">{description}</p>
      <Link
        href="/custom-printing"
        className="inline-flex items-center justify-center rounded-md bg-primary px-3 py-2 text-xs font-semibold text-primary-foreground"
      >
        Start Custom Print Quote
      </Link>
    </div>
  );
}
