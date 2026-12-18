"use client";

import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ApiError, apiRequest, withQuery } from "@/services/api";
import type { AdminOrder } from "@/services/responses";
import { AccessDenied, accessDeniedStatus, type DeniedStatus } from "@/components/layout/AccessDenied";

export default function AdminOrdersPage() {
  const [orders, setOrders] = useState<AdminOrder[]>([]);
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [shippingId, setShippingId] = useState<number | null>(null);
  const [denied, setDenied] = useState<DeniedStatus | null>(null);
  const [loaded, setLoaded] = useState(false);

  async function load(q = "") {
    try {
      setOrders(await apiRequest<AdminOrder[]>(withQuery("/admin/orders/", { q })));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Order Manager role required.");
    }
  }

  useEffect(() => {
    apiRequest<AdminOrder[]>("/admin/orders/")
      .then(setOrders)
      .catch((err) => {
        const status = accessDeniedStatus(err);
        if (status) setDenied(status);
        else setError(err instanceof ApiError ? err.message : "Could not load orders.");
      })
      .finally(() => setLoaded(true));
  }, []);

  async function handleShip(orderId: number) {
    setError(null);
    setNotice(null);
    setShippingId(orderId);
    try {
      const shipment = await apiRequest<{ awb_number: string; courier: string }>("/admin/shipping/shipments/", {
        method: "POST",
        body: JSON.stringify({ order_id: orderId }),
      });
      setNotice(`Shipment created via ${shipment.courier || "courier"} (AWB: ${shipment.awb_number}).`);
      await load(query);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create shipment.");
    } finally {
      setShippingId(null);
    }
  }

  if (denied) return <AccessDenied title="Order Management Cockpit" status={denied} />;

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Order Management Cockpit</h1>
      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}
      {notice && (
        <div role="status" className="rounded-md border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          {notice}
        </div>
      )}
      <div className="flex gap-2">
        <Input
          placeholder="Search order # or email..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <Button type="button" onClick={() => load(query)}>
          Filter
        </Button>
      </div>
      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-left text-sm">
          <thead className="bg-muted">
            <tr>
              <th className="p-3">Order #</th>
              <th className="p-3">Customer</th>
              <th className="p-3">Status</th>
              <th className="p-3">Total</th>
              <th className="p-3">Actions</th>
            </tr>
          </thead>
          <tbody>
            {!loaded && (
              <tr>
                <td colSpan={5} role="status" className="p-3 text-muted-foreground">Loading orders…</td>
              </tr>
            )}
            {loaded && !error && orders.length === 0 && (
              <tr>
                <td colSpan={5} className="p-3 text-muted-foreground">No orders found.</td>
              </tr>
            )}
            {orders.map((o) => (
              <tr key={o.id} className="border-t border-border">
                <td className="p-3 font-mono font-bold">{o.order_number}</td>
                <td className="p-3">{o.customer_email}</td>
                <td className="p-3">{o.status}</td>
                <td className="p-3">₹{o.total_inr}</td>
                <td className="p-3">
                  {(o.status === "paid" || o.status === "processing") && (
                    <Button size="sm" loading={shippingId === o.id} onClick={() => handleShip(o.id)}>
                      {shippingId === o.id ? "Shipping…" : "Create Shipment"}
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Card className="p-4 text-xs text-muted-foreground">
        All order status transitions and shipments are audited.
      </Card>
    </div>
  );
}
