"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AccountHeader } from "@/components/account/AccountHeader";
import { ReturnRequestForm } from "@/components/storefront/ReturnRequestForm";
import { SoldBy } from "@/components/storefront/SoldBy";
import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { icons } from "@/components/ui/icons";
import { Loading, SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState, SignInNeeded } from "@/components/ui/states";
import { usePolling } from "@/hooks/usePolling";
import { formatDate } from "@/lib/date";
import { formatPrice } from "@/lib/price";
import { ApiError, apiRequest } from "@/services/api";
import type { CustomerOrder } from "@/services/responses";

/** Nothing more happens to an order in these states without the customer acting. */
const FINISHED = ["cancelled", "refunded", "returned", "delivered"];

export default function OrdersPage() {
  const [orders, setOrders] = useState<CustomerOrder[] | null>(null);
  const [problem, setProblem] = useState<"signIn" | "failed" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(() => apiRequest<CustomerOrder[]>("/orders/").then(
    (rows) => { setOrders(rows); setProblem(null); },
    (err) => setProblem(err instanceof ApiError && [401, 403].includes(err.status) ? "signIn" : "failed"),
  ), []);
  useEffect(() => { void load(); }, [load]);

  usePolling(async (signal) => {
    const latest = await apiRequest<CustomerOrder[]>("/orders/", { signal });
    if (!signal.aborted) setOrders(latest);
  }, !!orders?.some((order) => !FINISHED.includes(order.status)));

  async function handleCancel(order: CustomerOrder) {
    setError(null);
    setNotice(null);
    try {
      await apiRequest(`/orders/${order.order_number}/cancel/`, { method: "POST" });
      setNotice(
        order.status === "pending_payment"
          ? `Order ${order.order_number} is cancelled.`
          : `Order ${order.order_number} is cancelled. ${formatPrice(order.total_inr)} will be refunded to the payment method you used.`
      );
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not cancel order.");
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6 py-4">
      <AccountHeader
        title="My Orders"
        action={<Link href="/shop" className={buttonVariants({ variant: "outline" })}>Continue shopping</Link>}
      />
      {error && <Alert>{error}</Alert>}
      {notice && <Alert tone="success">{notice}</Alert>}
      {!orders ? (
        problem === "signIn" ? (
          <>
            <SignInNeeded what="see your orders" />
            <p className="text-center text-sm text-muted-foreground">
              Ordered without an account? <Link href="/tracking" className="font-semibold text-primary underline">Track your order</Link>
            </p>
          </>
        ) : problem ? <ErrorState title="Your orders could not be loaded" onRetry={() => void load()} />
          : <Loading label="Loading orders…"><SkeletonRows /></Loading>
      ) : orders.length === 0 ? (
        <EmptyState icon={icons.orders} title="No orders found." text="Your orders appear here after checkout.">
          <Link href="/shop" className={buttonVariants()}>Browse products</Link>
        </EmptyState>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => (
            <Card key={order.id} role="group" aria-label={`Order ${order.order_number}`} className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
                <div className="min-w-0 space-y-1">
                  <p className="break-all font-mono text-lg font-bold">{order.order_number}</p>
                  <p className="text-muted-foreground">
                    {formatDate(order.created_at) && <>Ordered on <time dateTime={order.created_at}>{formatDate(order.created_at)}</time>{" · "}</>}
                    <strong className="text-foreground">{formatPrice(order.total_inr)}</strong>
                  </p>
                </div>
                <span aria-live="polite"><StatusBadge status={order.status} /></span>
              </div>
              {order.lines.length > 0 && (
                <ul className="space-y-2 border-t border-border pt-4 text-sm">
                  {order.lines.map((line) => (
                    <li key={line.id} className="flex justify-between gap-4">
                      <span className="min-w-0">
                        <span className="font-semibold">{line.name}</span>
                        {line.variant_title && <span className="text-muted-foreground"> · {line.variant_title}</span>}
                      </span>
                      <span className="shrink-0 text-muted-foreground">Qty {line.quantity}</span>
                    </li>
                  ))}
                </ul>
              )}
              <SoldBy seller={order.seller} />
              <div className="flex flex-wrap items-start gap-3 border-t border-border pt-4">
                <Link href={`/tracking?order=${encodeURIComponent(order.order_number)}`} className={buttonVariants({ variant: "outline" })}>
                  <icons.delivery size={16} aria-hidden="true" /> Track order
                </Link>
                {["pending_payment", "paid", "processing"].includes(order.status) && (
                  <Button variant="ghost" onClick={() => handleCancel(order)}>Cancel Order</Button>
                )}
                {order.status === "delivered" && order.lines.length > 0 && <ReturnRequestForm order={order.id} lines={order.lines} />}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
