import React from "react";
import Link from "next/link";

export function RequestQuoteButton({
  sku,
  label = "Request Bulk Quote",
}: {
  sku?: string;
  label?: string;
}) {
  const href = sku ? `/b2b?sku=${encodeURIComponent(sku)}#enterprise-enquiry` : "/b2b#enterprise-enquiry";
  return (
    <Link
      href={href}
      className="inline-flex items-center justify-center rounded-md border border-border bg-surface px-3 py-2 text-xs font-semibold text-primary hover:border-primary"
    >
      {label}
    </Link>
  );
}
