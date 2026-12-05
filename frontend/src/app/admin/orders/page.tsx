"use client";

import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ApiError, apiRequest } from "@/services/api";

interface AdminOrder {
  id: number;
  order_number: string;
  customer_email: string;
  status: string;
  total_inr: string;
}

export default function AdminOrdersPage() {
  const [orders, setOrders] = useState<AdminOrder[]>([]);
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function load(q = "") {
    try {
      const qs = q ? `?q=${encodeURIComponent(q)}` : "";
      setOrders(await apiRequest<AdminOrder[]>(`/admin/orders/${qs}`));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Order Manager role required.");
    }
  }

  useEffect(() => {
    apiRequest<AdminOrder[]>("/admin/orders/")
      .then(setOrders)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Order Manager role required.")
      );
  }, []);

  async function handleShip(orderId: number) {
    setError(null);
    try {
      await apiRequest("/admin/shipping/shipments/", {
        method: "POST",
        body: JSON.stringify({ order_id: orderId }),
      });
      await load(query);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create shipment.");
    }
  }

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Order Management Cockpit</h1>
      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-400">
          {error}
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
            {orders.map((o) => (
              <tr key={o.id} className="border-t border-border">
                <td className="p-3 font-mono font-bold">{o.order_number}</td>
                <td className="p-3">{o.customer_email}</td>
                <td className="p-3">{o.status}</td>
                <td className="p-3">₹{o.total_inr}</td>
                <td className="p-3">
                  {(o.status === "paid" || o.status === "processing") && (
                    <Button size="sm" onClick={() => handleShip(o.id)}>
                      Create Shipment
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
