"use client";

import { useState } from "react";
import { AccountCollection } from "@/components/storefront/AccountCollection";
import { SoldBy } from "@/components/storefront/SoldBy";
import { apiRequest, resolvePublicBackendUrl } from "@/services/api";
import type { CustomerInvoice } from "@/services/responses";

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
                <div className="space-y-1">
                  <p className="font-semibold">{item.invoice_number}</p>
                  <p className="text-sm text-muted-foreground">
                    <time dateTime={item.issued_at}>{new Date(item.issued_at).toLocaleDateString("en-IN", { dateStyle: "medium" })}</time> • ₹{item.total_inr}
                  </p>
                  <SoldBy seller={item.seller} address />
                </div>
                <button type="button" className="store-button store-button-secondary" onClick={() => void download(item.id)}>Download invoice</button>
              </li>
            ))}
          </ul>
        </>
      )}
    </AccountCollection>
  );
}
