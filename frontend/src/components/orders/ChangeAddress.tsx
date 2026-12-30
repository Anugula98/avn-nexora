"use client";

import { useRef, useState } from "react";
import { AddressFields } from "@/components/address/AddressFields";
import type { DeliveryAddress } from "@/components/address/useSavedAddresses";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { ApiError, apiRequest } from "@/services/api";
import type { CustomerOrderDetail } from "@/services/responses";

/** Sends an order somewhere else, until it is packed. */
export function ChangeAddress({ order, onChanged }: { order: CustomerOrderDetail; onChanged: (order: CustomerOrderDetail) => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [address, setAddress] = useState<DeliveryAddress | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function open() {
    const { recipient_name, phone, line1, line2 = "", city, state, pin_code } = order.shipping_address!;
    setAddress({ recipient_name, phone, line1, line2, city, state, pin_code });
    setError("");
    dialog.current?.showModal();
  }

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      onChanged(await apiRequest<CustomerOrderDetail>(`/orders/${encodeURIComponent(order.order_number)}/address/`, {
        method: "PUT", body: JSON.stringify(address),
      }));
      dialog.current?.close();
    } catch (failure) {
      setError(failure instanceof ApiError ? failure.message : "The address could not be changed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Button variant="outline" size="sm" className="mt-4" onClick={open}>Change address</Button>
      <p className="mt-2 text-slate-400">You can change it until we pack the order.</p>
      <Modal ref={dialog} title="Change the delivery address">
        {address && (
          <form onSubmit={save} className="space-y-4">
            {error && <Alert>{error}</Alert>}
            <AddressFields value={address} onChange={(changed) => setAddress({ ...address, ...changed })} />
            <p className="text-sm text-muted-foreground">
              The price stays the same. The delivery date can change with the PIN code. An invoice that you already have keeps the first address.
            </p>
            <div className="flex flex-wrap justify-end gap-3">
              <Button type="button" variant="outline" onClick={() => dialog.current?.close()}>Cancel</Button>
              <Button type="submit" loading={busy}>{busy ? "Saving…" : "Save address"}</Button>
            </div>
          </form>
        )}
      </Modal>
    </>
  );
}
