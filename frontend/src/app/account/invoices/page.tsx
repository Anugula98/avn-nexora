"use client";

import { useState } from "react";
import { AccountCollection } from "@/components/account/AccountCollection";
import { OrderLink } from "@/components/account/OrderLink";
import { Picture } from "@/components/account/Picture";
import { RecordCard } from "@/components/account/RecordCard";
import { SoldBy } from "@/components/storefront/SoldBy";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { formatPrice } from "@/lib/price";
import { apiRequest, resolvePublicBackendUrl } from "@/services/api";
import type { CustomerInvoice } from "@/services/responses";

export default function AccountInvoicesPage() {
  const [failed, setFailed] = useState<{ id: number; message: string }>();
  async function download(id: number) {
    setFailed(undefined);
    try {
      const data = await apiRequest<{ download_url: string }>(`/invoices/${id}/download-link/`, { cache: "no-store" });
      window.location.assign(resolvePublicBackendUrl(data.download_url));
    } catch (failure) {
      setFailed({ id, message: failure instanceof Error ? failure.message : "The invoice could not be downloaded." });
    }
  }

  return (
    <AccountCollection<CustomerInvoice>
      title="Invoices" path="/invoices/" icon={icons.invoices} what="see your invoices"
      empty="Your invoices will appear here after payment."
    >
      {(item) => (
        <RecordCard
          key={item.id} label={`Invoice ${item.invoice_number}`} title={item.invoice_number} date={item.issued_at}
          picture={<Picture icon={icons.invoices} />}
          action={(
            <Button variant="outline" onClick={() => void download(item.id)}>
              <icons.download size={16} aria-hidden="true" /> Download invoice
            </Button>
          )}
        >
          <p className="font-display text-lg font-bold tabular-nums">{formatPrice(item.total_inr)}</p>
          <OrderLink number={item.order_number} />
          <SoldBy seller={item.seller} address />
          {failed?.id === item.id && <Alert>{failed.message}</Alert>}
        </RecordCard>
      )}
    </AccountCollection>
  );
}
