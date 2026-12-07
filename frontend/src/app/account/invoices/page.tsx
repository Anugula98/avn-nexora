"use client";

import { useState } from "react";
import { AccountCollection } from "@/components/storefront/AccountCollection";
import { apiRequest, resolvePublicBackendUrl } from "@/services/api";

interface CustomerInvoice { id: number; invoice_number: string }

export default function AccountInvoicesPage() {
  const [error, setError] = useState("");
  async function download(id: number) {
    setError("");
    try {
      const data = await apiRequest<{ download_url: string }>(`/invoices/${id}/download-link/`, { cache: "no-store" });
      window.location.assign(resolvePublicBackendUrl(data.download_url));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "The invoice could not be downloaded.");
    }
  }

  return (
    <AccountCollection<CustomerInvoice> title="Invoices" path="/invoices/" empty="Your invoices will appear here after payment.">
      {(items) => (
        <>
          {error && <p role="alert">{error}</p>}
          <ul className="divide-y divide-border rounded-md border border-border bg-surface px-4">
            {items.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
                <span className="font-semibold">{item.invoice_number}</span>
                <button type="button" className="store-button store-button-secondary" onClick={() => void download(item.id)}>Download invoice</button>
              </li>
            ))}
          </ul>
        </>
      )}
    </AccountCollection>
  );
}
