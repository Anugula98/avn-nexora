import React from "react";

export function InvoiceDownload({
  downloadUrl,
  label = "Download GST Invoice (PDF)",
}: {
  downloadUrl: string;
  label?: string;
}) {
  return (
    <a
      href={downloadUrl}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center justify-center rounded-md border border-border bg-surface px-3 py-2 text-xs font-semibold text-primary hover:border-primary"
    >
      {label}
    </a>
  );
}
