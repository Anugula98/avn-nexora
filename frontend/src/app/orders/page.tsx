"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ReturnRequestForm } from "@/components/storefront/ReturnRequestForm";
import { SoldBy } from "@/components/storefront/SoldBy";
import { usePolling } from "@/hooks/usePolling";
import { ApiError, apiRequest } from "@/services/api";
import type { CustomerOrder } from "@/services/responses";

/** Nothing more happens to an order in these states without the customer acting. */
const FINISHED = ["cancelled", "refunded", "returned", "delivered"];

export default function OrdersPage() {
  const [orders, setOrders] = useState<CustomerOrder[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  async function load() {
    try {
      setOrders(await apiRequest<CustomerOrder[]>("/orders/"));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Sign in to view your orders.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    apiRequest<CustomerOrder[]>("/orders/")
      .then(setOrders)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Sign in to view your orders.")
      )
      .finally(() => setLoading(false));
  }, []);

  usePolling(async (signal) => {
    const latest = await apiRequest<CustomerOrder[]>("/orders/", { signal });
    if (!signal.aborted) setOrders(latest);
  }, orders.some((order) => !FINISHED.includes(order.status)));

  async function handleCancel(order: CustomerOrder) {
    setError(null);
    setNotice(null);
    try {
      await apiRequest(`/orders/${order.order_number}/cancel/`, { method: "POST" });
      setNotice(
        order.status === "pending_payment"
          ? `Order ${order.order_number} is cancelled.`
          : `Order ${order.order_number} is cancelled. ₹${order.total_inr} will be refunded to the payment method you used.`
      );
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not cancel order.");
    }
  }

  if (loading) return <p className="py-8 text-sm text-muted-foreground">Loading orders...</p>;

  return (
    <div className="space-y-6 py-4">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">My Orders</h1>
        <Link href="/shop" className={buttonVariants({ variant: "outline" })}>
          Continue Shopping
        </Link>
      </div>
      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}
      {notice && (
        <div role="status" className="rounded-md border border-green-500/40 bg-green-500/10 p-3 text-sm text-green-700 dark:text-green-300">
          {notice}
        </div>
      )}
      {orders.length === 0 ? !error && (
        <Card className="p-6 text-center text-sm text-muted-foreground">No orders found.</Card>
      ) : (
        <div className="space-y-4">
          {orders.map((o) => (
            <Card key={o.id} role="group" aria-label={`Order ${o.order_number}`} className="flex flex-wrap items-center justify-between gap-4 p-4">
              <div>
                <p className="font-mono font-bold">{o.order_number}</p>
                <p className="text-xs text-muted-foreground">
                  Status: <span aria-live="polite" className="font-semibold text-foreground">{o.status}</span> • ₹{o.total_inr}
                </p>
                <SoldBy seller={o.seller} />
                <Link href={`/tracking?order=${encodeURIComponent(o.order_number)}`} className="mt-2 inline-flex text-sm font-semibold text-primary underline">Track order</Link>
              </div>
              {["pending_payment", "paid", "processing"].includes(o.status) && (
                <Button size="sm" variant="outline" onClick={() => handleCancel(o)}>
                  Cancel Order
                </Button>
              )}
              {o.status === "delivered" && !!o.lines.length && <ReturnRequestForm order={o.id} lines={o.lines} />}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
