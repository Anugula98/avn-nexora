"use client";

import { useState } from "react";
import { PaymentCheckout, type CheckoutPayment } from "@/components/storefront/PaymentCheckout";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { useOrderingPaused } from "@/hooks/useOrderingPaused";
import { formatPrice } from "@/lib/price";
import { ApiError, apiRequest } from "@/services/api";
import type { CustomerOrderDetail } from "@/services/responses";

/** For an order that was placed but not paid, for example because the customer closed the checkout. */
export function PayNow({ order, onPaid }: { order: CustomerOrderDetail; onPaid: () => void }) {
  const [payment, setPayment] = useState<CheckoutPayment | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const paused = useOrderingPaused();
  const address = order.shipping_address;

  async function start() {
    setBusy(true);
    setError("");
    try {
      setPayment(await apiRequest<CheckoutPayment>(`/payments/orders/${encodeURIComponent(order.order_number)}/initiate/`, { method: "POST", body: "{}" }));
    } catch (failure) {
      setError(failure instanceof ApiError ? failure.message : "The payment could not start.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="pay-now" className="rounded-xl border border-amber-500/50 bg-[#151E2B] p-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="min-w-0">
          <h2 id="pay-now" className="text-lg font-bold text-white">This order is not paid yet</h2>
          <p className="mt-1 text-sm text-slate-300">We start on it as soon as you pay. Unpaid orders are cancelled 30 minutes after they were placed.</p>
        </div>
        {!payment && !paused && (
          <Button variant="cart" size="lg" loading={busy} onClick={start}>
            {!busy && <icons.securePayment size={20} aria-hidden="true" />}
            {busy ? "Opening the payment…" : `Pay now, ${formatPrice(order.total_inr)}`}
          </Button>
        )}
      </div>
      {paused && <Alert tone="info" className="mt-4">Payment is paused for now. Please come back soon.</Alert>}
      {error && <Alert className="mt-4">{error}</Alert>}
      {payment && (
        <div className="mt-4">
          <PaymentCheckout
            startNow payment={payment} onPaid={onPaid}
            customer={address ? { name: address.recipient_name, email: order.customer_email, contact: address.phone } : undefined}
          />
        </div>
      )}
    </section>
  );
}
