"use client";

import { useEffect, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { ApiError, apiRequest } from "@/services/api";
import { CART_CHANGED, type CartSummary } from "@/services/catalog";
import type { CustomerOrderDetail } from "@/services/responses";
import { PayNow } from "./PayNow";

/**
 * On the cart page: placing an order empties the cart, so a customer who comes back from the payment
 * would find nothing. Here they can still pay, or take the products back to the cart.
 */
export function UnpaidOrder({ onReturned }: { onReturned: (cart: CartSummary) => void }) {
  const [order, setOrder] = useState<CustomerOrderDetail | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: "success" | "warning" | "danger"; text: string } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    // The cart works without it.
    apiRequest<{ order: CustomerOrderDetail | null }>("/orders/unpaid/", { signal: controller.signal, cache: "no-store" }).then(
      (found) => { if (!controller.signal.aborted) setOrder(found.order); },
      () => undefined,
    );
    return () => controller.abort();
  }, []);

  async function change() {
    if (!order) return;
    setBusy(true);
    setMessage(null);
    try {
      const { cart, missed } = await apiRequest<{ cart: CartSummary; missed: string[] }>("/orders/unpaid/back-to-cart/", {
        method: "POST", body: JSON.stringify({ order_number: order.order_number }),
      });
      setOrder(null);
      setMessage(missed.length
        ? { tone: "warning", text: `Order ${order.order_number} is cancelled. Not back in your cart: ${missed.join(", ")}. It is sold out, no longer available, or over the limit for one order.` }
        : { tone: "success", text: `Order ${order.order_number} is cancelled and its products are back in your cart.` });
      onReturned(cart);
      window.dispatchEvent(new Event(CART_CHANGED));
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 409) setOrder(null); // paid or cancelled meanwhile
      setMessage({ tone: "danger", text: failure instanceof ApiError ? failure.message : "The order could not be changed." });
    } finally {
      setBusy(false);
    }
  }

  const catalogueOnly = order?.lines.every((line) => line.variant_id !== null);
  return (
    <div className="space-y-4 empty:hidden">
      {message && <Alert tone={message.tone}>{message.text}</Alert>}
      {order && (
        <PayNow
          order={order}
          text={`Order ${order.order_number}: ${order.lines.map((line) => `${line.quantity} × ${line.name}`).join(", ")}. It is saved for 30 minutes after you placed it.`}
          onPaid={() => {
            setMessage({ tone: "success", text: `Thank you. Order ${order.order_number} is paid.` });
            setOrder(null);
          }}
        >
          {catalogueOnly && (
            <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
              <Button variant="outline" loading={busy} onClick={() => void change()}>
                {busy ? "Changing the order…" : "Change order"}
              </Button>
              <p className="text-sm text-muted-foreground">Cancels this order and puts its products back in your cart.</p>
            </div>
          )}
        </PayNow>
      )}
    </div>
  );
}
