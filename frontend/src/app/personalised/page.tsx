"use client";

import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/services/api";
import {
  approvePersonalisedDesign,
  createPersonalisedOrder,
  listPersonalisedOrders,
  listPersonalisedTypes,
  type PersonalisedOrderDto,
  type PersonalisedProductTypeDto,
  requestPersonalisedRevision,
} from "@/services/personalised";

export default function PersonalisedProductsPage() {
  const [types, setTypes] = useState<PersonalisedProductTypeDto[]>([]);
  const [orders, setOrders] = useState<PersonalisedOrderDto[]>([]);
  const [selectedCode, setSelectedCode] = useState("");
  const [customText, setCustomText] = useState("");
  const [optionValues, setOptionValues] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    listPersonalisedTypes()
      .then((res) => {
        setTypes(res);
        if (res.length > 0) setSelectedCode(res[0].code);
      })
      .catch(() => undefined);
    listPersonalisedOrders()
      .then(setOrders)
      .catch(() => undefined);
  }, []);

  const selectedType = types.find((t) => t.code === selectedCode) ?? null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedCode) return;
    setBusy(true);
    setError("");
    try {
      const created = await createPersonalisedOrder({
        product_type_code: selectedCode,
        custom_text: customText,
        option_values: optionValues,
      });
      setOrders((prev) => [created, ...prev]);
      setCustomText("");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Sign in to submit a personalised product order."
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleApprove(orderId: string) {
    try {
      const updated = await approvePersonalisedDesign(orderId);
      setOrders((prev) => prev.map((o) => (o.id === orderId ? updated : o)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not approve design.");
    }
  }

  async function handleRevision(orderId: string) {
    try {
      const updated = await requestPersonalisedRevision(
        orderId,
        "Please adjust proportions before production."
      );
      setOrders((prev) => prev.map((o) => (o.id === orderId ? updated : o)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not request revision.");
    }
  }

  return (
    <main className="mx-auto max-w-5xl px-4 py-8 space-y-8">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-foreground">
          Personalised 3D Printed Products
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Order custom statues, busts, keychains, nameplates, corporate gifts, miniatures, and home
          décor. Every design goes through preview and customer approval before production.
        </p>
      </div>

      {error && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          {error}
        </p>
      )}

      <form onSubmit={handleSubmit} className="rounded-xl border border-border bg-surface p-6 space-y-4">
        <h2 className="text-lg font-semibold text-foreground">Start a Personalised Order</h2>
        <div>
          <label htmlFor="ptype" className="block text-sm font-medium text-foreground mb-1">
            Product Type
          </label>
          <select
            id="ptype"
            value={selectedCode}
            onChange={(e) => setSelectedCode(e.target.value)}
            className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
          >
            {types.map((t) => (
              <option key={t.id} value={t.code}>
                {t.name}
              </option>
            ))}
          </select>
        </div>

        {(selectedType?.option_schema ?? []).map((field) => (
          <div key={field.key}>
            <label htmlFor={`opt-${field.key}`} className="block text-sm font-medium text-foreground mb-1">
              {field.label}
            </label>
            <input
              id={`opt-${field.key}`}
              required={field.required}
              value={optionValues[field.key] ?? ""}
              onChange={(e) =>
                setOptionValues({ ...optionValues, [field.key]: e.target.value })
              }
              className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
            />
          </div>
        ))}

        <div>
          <label htmlFor="custom-text" className="block text-sm font-medium text-foreground mb-1">
            Custom Text / Design Instructions
          </label>
          <textarea
            id="custom-text"
            rows={3}
            value={customText}
            onChange={(e) => setCustomText(e.target.value)}
            placeholder="Engraving text, pose notes, or gift message..."
            className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
        </div>

        <Button type="submit" disabled={busy || !selectedCode}>
          {busy ? "Submitting..." : "Submit Personalised Order"}
        </Button>
      </form>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold text-foreground">Your Design Reviews</h2>
        {orders.map((order) => (
          <div key={order.id} className="rounded-xl border border-border bg-surface p-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold text-foreground">
                {order.order_number} — {order.product_type_name}
              </p>
              <span className="text-xs font-medium text-muted-foreground">
                Status: <strong className="text-foreground">{order.status}</strong>
              </span>
            </div>
            {order.status === "preview_uploaded" && (
              <div className="flex gap-2">
                <Button size="sm" onClick={() => handleApprove(order.id)}>
                  Approve Design
                </Button>
                <Button size="sm" variant="outline" onClick={() => handleRevision(order.id)}>
                  Request Revision
                </Button>
              </div>
            )}
          </div>
        ))}
      </section>
    </main>
  );
}
