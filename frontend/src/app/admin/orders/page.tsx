"use client";

import React, { useEffect, useRef, useState } from "react";
import { AccessDenied, accessDeniedStatus, type DeniedStatus } from "@/components/layout/AccessDenied";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { formatDate, formatDateTime } from "@/lib/date";
import { formatPrice } from "@/lib/price";
import { ApiError, apiRequest, withQuery, type ApiPathWithQuery } from "@/services/api";
import type { AdminOrder } from "@/services/responses";

const STATUS_OPTIONS = [
  { value: "", label: "All statuses" },
  { value: "pending_payment", label: "Pending payment" },
  { value: "paid", label: "Paid" },
  { value: "processing", label: "Processing" },
  { value: "shipped", label: "Shipped" },
  { value: "delivered", label: "Delivered" },
  { value: "cancelled", label: "Cancelled" },
];

export default function AdminOrdersPage() {
  const [orders, setOrders] = useState<AdminOrder[]>([]);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [shippingId, setShippingId] = useState<number | null>(null);
  const [transitioningId, setTransitioningId] = useState<number | null>(null);
  const [savingDetails, setSavingDetails] = useState(false);
  const [selected, setSelected] = useState<AdminOrder | null>(null);
  const [denied, setDenied] = useState<DeniedStatus | null>(null);
  const [loaded, setLoaded] = useState(false);
  // While a new list is on its way the row buttons wait: the rows are about to move, and a click
  // could be lost or land on another order.
  const [refreshing, setRefreshing] = useState(false);
  const latestLoad = useRef(0);
  const detailModal = useRef<HTMLDialogElement>(null);

  // Editable OMS fields inside the detail modal
  const [editRecipient, setEditRecipient] = useState("");
  const [editPhone, setEditPhone] = useState("");
  const [editLine1, setEditLine1] = useState("");
  const [editLine2, setEditLine2] = useState("");
  const [editCity, setEditCity] = useState("");
  const [editState, setEditState] = useState("");
  const [editPin, setEditPin] = useState("");
  const [editExpectedDate, setEditExpectedDate] = useState("");
  const [editEstimatedDays, setEditEstimatedDays] = useState("");
  const [transitionReason, setTransitionReason] = useState("");

  async function load(q = query, st = statusFilter) {
    const turn = ++latestLoad.current;
    setRefreshing(true);
    try {
      const next = await apiRequest<AdminOrder[]>(withQuery("/admin/orders/", { q, status: st }));
      if (turn !== latestLoad.current) return; // a newer search replaced this one
      setOrders(next);
      if (selected) {
        const refreshed = next.find((o) => o.id === selected.id) ?? null;
        setSelected(refreshed);
      }
    } catch (err) {
      if (turn === latestLoad.current) setError(err instanceof ApiError ? err.message : "Order Manager role required.");
    } finally {
      if (turn === latestLoad.current) setRefreshing(false);
    }
  }

  useEffect(() => {
    apiRequest<AdminOrder[]>("/admin/orders/")
      .then((first) => { if (latestLoad.current === 0) setOrders(first); })
      .catch((err) => {
        const status = accessDeniedStatus(err);
        if (status) setDenied(status);
        else setError(err instanceof ApiError ? err.message : "Could not load orders.");
      })
      .finally(() => setLoaded(true));
  }, []);

  function openDetails(order: AdminOrder) {
    setSelected(order);
    setEditRecipient(order.shipping_address?.recipient_name ?? "");
    setEditPhone(order.shipping_address?.phone ?? "");
    setEditLine1(order.shipping_address?.line1 ?? "");
    setEditLine2(order.shipping_address?.line2 ?? "");
    setEditCity(order.shipping_address?.city ?? "");
    setEditState(order.shipping_address?.state ?? "");
    setEditPin(order.shipping_address?.pin_code ?? "");
    setEditExpectedDate(order.expected_delivery_date ?? "");
    setEditEstimatedDays(order.estimated_days ? String(order.estimated_days) : "");
    setTransitionReason("");
    detailModal.current?.showModal();
  }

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
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create shipment.");
    } finally {
      setShippingId(null);
    }
  }

  async function handleTransition(orderId: number, toStatus: string) {
    setError(null);
    setNotice(null);
    setTransitioningId(orderId);
    try {
      await apiRequest(`/admin/orders/${orderId}/transition/`, {
        method: "POST",
        body: JSON.stringify({
          to_status: toStatus,
          reason: transitionReason.trim() || `Updated to ${toStatus} in OMS`,
        }),
      });
      setNotice(`Order status updated to ${toStatus}.`);
      setTransitionReason("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update order status.");
    } finally {
      setTransitioningId(null);
    }
  }

  async function handleSaveDetails(e: React.FormEvent) {
    e.preventDefault();
    if (!selected) return;
    setError(null);
    setNotice(null);
    setSavingDetails(true);
    try {
      const payload: Record<string, unknown> = {
        expected_delivery_date: editExpectedDate || null,
        estimated_days: editEstimatedDays ? Number(editEstimatedDays) : null,
      };
      if (selected.shipping_address) {
        payload.shipping_address = {
          recipient_name: editRecipient,
          phone: editPhone,
          line1: editLine1,
          line2: editLine2,
          city: editCity,
          state: editState,
          pin_code: editPin,
        };
      }
      await apiRequest(`/admin/orders/${selected.id}/` as ApiPathWithQuery, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      setNotice(`Order ${selected.order_number} details saved.`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not save order details.");
    } finally {
      setSavingDetails(false);
    }
  }

  if (denied) return <AccessDenied title="Order Management Cockpit" status={denied} />;

  return (
    <div className="space-y-6 py-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold">Order Management Cockpit</h1>
          <p className="text-sm text-muted-foreground">
            Inspect orders, update delivery details, transition statuses, and book courier shipments.
          </p>
        </div>
      </div>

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

      <div className="flex flex-wrap gap-2">
        <Input
          placeholder="Search order #, name or email..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="max-w-xs"
        />
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => {
            const next = e.target.value;
            setStatusFilter(next);
            void load(query, next);
          }}
          className="h-10 rounded-md border border-input bg-surface px-3 text-sm text-foreground"
        >
          {STATUS_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>{opt.label}</option>
          ))}
        </select>
        <Button type="button" onClick={() => void load(query, statusFilter)}>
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
              <th className="p-3">Expected Delivery</th>
              <th className="p-3">Total</th>
              <th className="p-3">Actions</th>
            </tr>
          </thead>
          <tbody>
            {!loaded && (
              <tr>
                <td colSpan={6} role="status" className="p-3 text-muted-foreground">Loading orders…</td>
              </tr>
            )}
            {loaded && !refreshing && !error && orders.length === 0 && (
              <tr>
                <td colSpan={6} className="p-3 text-muted-foreground">No orders found.</td>
              </tr>
            )}
            {orders.map((o) => (
              <tr key={o.id} className="border-t border-border">
                <td className="p-3 font-mono font-bold">
                  {o.order_number}
                  {o.created_at && (
                    <span className="block font-sans text-xs font-normal text-muted-foreground">
                      {formatDateTime(o.created_at)}
                    </span>
                  )}
                </td>
                <td className="p-3">
                  {o.shipping_address?.recipient_name && (
                    <span className="block font-medium">{o.shipping_address.recipient_name}</span>
                  )}
                  <span className="text-muted-foreground">{o.customer_email}</span>
                </td>
                <td className="p-3"><StatusBadge status={o.status} /></td>
                <td className="p-3 text-muted-foreground">
                  {o.expected_delivery_date ? formatDate(o.expected_delivery_date) : "—"}
                </td>
                <td className="p-3 font-semibold tabular-nums">{formatPrice(o.total_inr)}</td>
                <td className="p-3">
                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" variant="outline" disabled={refreshing} onClick={() => openDetails(o)}>
                      Manage
                    </Button>
                    {(o.status === "paid" || o.status === "processing") && (
                      <Button size="sm" loading={shippingId === o.id} disabled={refreshing} onClick={() => void handleShip(o.id)}>
                        {shippingId === o.id ? "Shipping…" : "Create Shipment"}
                      </Button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Card className="p-4 text-xs text-muted-foreground">
        All order status transitions, address edits, and shipments are audited.
      </Card>

      <Modal ref={detailModal} title={selected ? `Manage ${selected.order_number}` : "Order details"}>
        {selected && (
          <div className="space-y-6 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
              <div>
                <p className="font-semibold">{selected.customer_email}</p>
                <p className="text-xs text-muted-foreground">Placed {formatDateTime(selected.created_at)}</p>
              </div>
              <StatusBadge status={selected.status} />
            </div>

            <div className="space-y-2">
              <p className="font-semibold">Items ({selected.lines?.length ?? 0})</p>
              <ul className="divide-y divide-border rounded-md border border-border px-3">
                {(selected.lines ?? []).map((line) => (
                  <li key={line.id} className="flex justify-between gap-2 py-2">
                    <span>{line.name}{line.variant_title ? ` (${line.variant_title})` : ""} × {line.quantity}{line.personal_text && <strong className="block break-words">Customer’s text: {line.personal_text}</strong>}</span>
                    <span className="font-medium tabular-nums">{formatPrice(line.line_total_inr)}</span>
                  </li>
                ))}
              </ul>
            </div>

            <form onSubmit={(e) => void handleSaveDetails(e)} className="space-y-3 border-t border-border pt-4">
              <p className="font-semibold">Delivery &amp; Address Details</p>
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Expected delivery date">
                  <Input
                    type="date"
                    value={editExpectedDate}
                    onChange={(e) => setEditExpectedDate(e.target.value)}
                  />
                </Field>
                <Field label="Estimated days">
                  <Input
                    type="number"
                    min={1}
                    max={90}
                    value={editEstimatedDays}
                    onChange={(e) => setEditEstimatedDays(e.target.value)}
                  />
                </Field>
              </div>
              {selected.shipping_address && (
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Recipient name">
                    <Input value={editRecipient} onChange={(e) => setEditRecipient(e.target.value)} />
                  </Field>
                  <Field label="Phone">
                    <Input value={editPhone} onChange={(e) => setEditPhone(e.target.value)} />
                  </Field>
                  <Field label="Address line 1" className="sm:col-span-2">
                    <Input value={editLine1} onChange={(e) => setEditLine1(e.target.value)} />
                  </Field>
                  <Field label="Address line 2" className="sm:col-span-2">
                    <Input value={editLine2} onChange={(e) => setEditLine2(e.target.value)} />
                  </Field>
                  <Field label="City">
                    <Input value={editCity} onChange={(e) => setEditCity(e.target.value)} />
                  </Field>
                  <Field label="State">
                    <Input value={editState} onChange={(e) => setEditState(e.target.value)} />
                  </Field>
                  <Field label="PIN code">
                    <Input
                      maxLength={6}
                      value={editPin}
                      onChange={(e) => setEditPin(e.target.value.replace(/\D/g, "").slice(0, 6))}
                    />
                  </Field>
                </div>
              )}
              <div className="flex justify-end">
                <Button type="submit" size="sm" loading={savingDetails}>
                  {savingDetails ? "Saving…" : "Save Details"}
                </Button>
              </div>
            </form>

            <div className="space-y-3 border-t border-border pt-4">
              <p className="font-semibold">Status Actions</p>
              <Field label="Reason / note (optional)">
                <Input
                  placeholder="Reason for status change..."
                  value={transitionReason}
                  onChange={(e) => setTransitionReason(e.target.value)}
                />
              </Field>
              <div className="flex flex-wrap gap-2">
                {selected.status === "paid" && (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    loading={transitioningId === selected.id}
                    onClick={() => void handleTransition(selected.id, "processing")}
                  >
                    Mark Processing
                  </Button>
                )}
                {(selected.status === "paid" || selected.status === "processing") && (
                  <Button
                    type="button"
                    size="sm"
                    loading={shippingId === selected.id}
                    onClick={() => void handleShip(selected.id)}
                  >
                    Create Shipment
                  </Button>
                )}
                {selected.status === "shipped" && (
                  <Button
                    type="button"
                    size="sm"
                    loading={transitioningId === selected.id}
                    onClick={() => void handleTransition(selected.id, "delivered")}
                  >
                    Mark Delivered
                  </Button>
                )}
                {(selected.status === "pending_payment" || selected.status === "paid" || selected.status === "processing") && (
                  <Button
                    type="button"
                    size="sm"
                    variant="destructive"
                    loading={transitioningId === selected.id}
                    onClick={() => void handleTransition(selected.id, "cancelled")}
                  >
                    Cancel &amp; Refund
                  </Button>
                )}
              </div>
            </div>

            <div className="flex justify-end border-t border-border pt-3">
              <Button type="button" variant="outline" onClick={() => detailModal.current?.close()}>
                Close
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
