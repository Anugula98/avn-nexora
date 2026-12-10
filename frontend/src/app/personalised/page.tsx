"use client";

import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/services/api";
import { getCartBadges } from "@/services/catalog";
import {
  approvePersonalisedDesign,
  createPersonalisedOrder,
  getPersonalisedAssetLink,
  listPersonalisedOrders,
  listPersonalisedTypes,
  type PersonalisedOrderDto,
  type PersonalisedProductTypeDto,
  requestPersonalisedRevision,
  uploadPersonalisedReference,
} from "@/services/personalised";

export default function PersonalisedProductsPage() {
  const [types, setTypes] = useState<PersonalisedProductTypeDto[]>([]);
  const [orders, setOrders] = useState<PersonalisedOrderDto[]>([]);
  const [selectedCode, setSelectedCode] = useState("");
  const [customText, setCustomText] = useState("");
  const [optionValues, setOptionValues] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [assetsBusy, setAssetsBusy] = useState<string | null>(null);
  const [message, setMessage] = useState("");

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    listPersonalisedTypes()
      .then((res) => {
        if (!active) return;
        setTypes(res);
        if (res.length > 0) setSelectedCode(res[0].code);
      })
      .catch(() => {
        if (active) setError("Personalised product options could not be loaded.");
      });
    getCartBadges(controller.signal).then(
      (badges) => {
        if (!active || !badges.authenticated) return;
        listPersonalisedOrders()
          .then((res) => {
            if (active) setOrders(res);
          })
          .catch(() => undefined);
      },
      () => undefined,
    );
    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  const selectedType = types.find((t) => t.code === selectedCode) ?? null;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedCode) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const created = await createPersonalisedOrder({
        product_type_code: selectedCode,
        custom_text: customText,
        option_values: optionValues,
      });
      setOrders((prev) => [created, ...prev]);
      setCustomText("");
      setOptionValues({});
      setMessage(`Design request ${created.order_number} was submitted. You can attach a reference below.`);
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

  async function handleRevision(orderId: string, notes: string) {
    try {
      const updated = await requestPersonalisedRevision(orderId, notes);
      setOrders((prev) => prev.map((o) => (o.id === orderId ? updated : o)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not request revision.");
    }
  }

  async function handleReference(event: React.FormEvent<HTMLFormElement>, orderId: string) {
    event.preventDefault();
    const form = event.currentTarget;
    const input = new FormData(form);
    const file = input.get("reference");
    if (!(file instanceof File) || file.size === 0) return;
    setAssetsBusy(orderId);
    setError("");
    setMessage("");
    try {
      const asset = await uploadPersonalisedReference(orderId, file, String(input.get("role")));
      setOrders((current) => current.map((order) => order.id === orderId
        ? { ...order, assets: [...order.assets, asset] } : order));
      form.reset();
      setMessage("Reference uploaded.");
    } catch (error) {
      setError(error instanceof ApiError ? error.message : "The reference could not be uploaded.");
    } finally {
      setAssetsBusy(null);
    }
  }

  async function downloadAsset(assetId: string) {
    try {
      window.location.assign(await getPersonalisedAssetLink(assetId));
    } catch (error) {
      setError(error instanceof ApiError ? error.message : "The protected download could not be opened.");
    }
  }

  return (
    <div className="mx-auto max-w-5xl py-4 space-y-8">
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
        <p role="alert" className="text-sm text-red-700 dark:text-red-400">
          {error}
        </p>
      )}
      {message && <p role="status" className="rounded-md border border-border bg-surface p-3 text-sm">{message}</p>}

      <form onSubmit={handleSubmit} className="rounded-xl border border-border bg-surface p-6 space-y-4">
        <h2 className="text-lg font-semibold text-foreground">Start a Personalised Order</h2>
        <div>
          <label htmlFor="ptype" className="block text-sm font-medium text-foreground mb-1">
            Product Type
          </label>
          <select
            id="ptype"
            value={selectedCode}
            onChange={(e) => { setSelectedCode(e.target.value); setOptionValues({}); }}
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
          <div key={order.id} role="group" aria-label={`Personalised order ${order.order_number}`} className="rounded-xl border border-border bg-surface p-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold text-foreground">
                {order.order_number} — {order.product_type_name}
              </p>
              <span className="text-xs font-medium text-muted-foreground">
                Status: <strong className="text-foreground">{order.status}</strong>
              </span>
            </div>
            {order.status === "preview_uploaded" && (
              <div className="flex flex-wrap items-start gap-2">
                <Button type="button" size="sm" onClick={() => handleApprove(order.id)}>
                  Approve Design
                </Button>
                <form className="flex flex-wrap items-start gap-2" onSubmit={(event) => {
                  event.preventDefault();
                  const notes = String(new FormData(event.currentTarget).get("notes") || "").trim();
                  if (notes) void handleRevision(order.id, notes);
                }}>
                  <input name="notes" aria-label="Revision instructions" required maxLength={2000} placeholder="Revision instructions" className="rounded-md border border-border bg-surface px-2 py-1.5 text-sm" />
                  <Button size="sm" variant="outline" type="submit">Request Revision</Button>
                </form>
              </div>
            )}
            {!!order.assets.length && (
              <ul className="space-y-1 text-sm">
                {order.assets.map((asset) => (
                  <li key={asset.id}>
                    <button type="button" className="font-semibold text-primary underline" onClick={() => void downloadAsset(asset.id)}>
                      {asset.role === "staff_preview" ? "Download design preview" : "Download reference"} · {asset.original_name}
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {["submitted", "revision_requested"].includes(order.status) && (
              <form className="mt-3 flex flex-wrap items-end gap-3 border-t border-border pt-3" onSubmit={(event) => void handleReference(event, order.id)}>
                <label className="grid min-w-0 gap-1 text-sm">Reference image
                  <input name="reference" type="file" accept="image/jpeg,image/png,image/webp" required className="max-w-full" />
                </label>
                <label className="grid gap-1 text-sm">Reference type
                  <select name="role" className="rounded-md border border-border bg-surface px-2 py-1.5">
                    <option value="customer_photo">Photo</option><option value="customer_logo">Logo</option>
                  </select>
                </label>
                <Button type="submit" size="sm" variant="outline" disabled={assetsBusy === order.id}>
                  {assetsBusy === order.id ? "Uploading…" : "Upload reference"}
                </Button>
              </form>
            )}
          </div>
        ))}
      </section>
    </div>
  );
}
