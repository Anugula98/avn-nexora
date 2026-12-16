"use client";

import { useState } from "react";
import { AccountCollection, recordList } from "@/components/storefront/AccountCollection";
import { SoldBy } from "@/components/storefront/SoldBy";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { formatDate } from "@/lib/date";
import { formatPrice } from "@/lib/price";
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
    <AccountCollection<CustomerInvoice>
      title="Invoices" path="/invoices/" icon={icons.invoices} what="see your invoices"
      empty="Your invoices will appear here after payment."
    >
      {(items) => (
        <>
          {error && <Alert>{error}</Alert>}
          <ul className={recordList}>
            {items.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center justify-between gap-4 py-5">
                <div className="min-w-0 space-y-1">
                  <p className="break-words font-display text-lg font-bold">{item.invoice_number}</p>
                  <p>
                    <time dateTime={item.issued_at} className="text-muted-foreground">{formatDate(item.issued_at)}</time>
                    {" · "}<strong>{formatPrice(item.total_inr)}</strong>
                  </p>
                  <SoldBy seller={item.seller} address />
                </div>
                <Button variant="outline" onClick={() => void download(item.id)}>
                  <icons.download size={16} aria-hidden="true" /> Download invoice
                </Button>
              </li>
            ))}
          </ul>
        </>
      )}
    </AccountCollection>
  );
}
