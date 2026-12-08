"use client";

import { useState, type FormEvent } from "react";
import { inventoryApi } from "@/services/inventory";

interface StockAdjustmentFormProps {
  onSuccess?: () => void;
}

export function StockAdjustmentForm({ onSuccess }: StockAdjustmentFormProps) {
  const [warehouseId, setWarehouseId] = useState("");
  const [variantId, setVariantId] = useState("");
  const [quantity, setQuantity] = useState("");
  const [adjustmentType, setAdjustmentType] = useState("adjustment_in");
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setMessage(null);
    try {
      await inventoryApi.createAdjustment({
        warehouse: Number(warehouseId),
        variant_id: Number(variantId),
        quantity: Number(quantity),
        adjustment_type: adjustmentType,
        reason,
      });
      setMessage("Adjustment request created in pending state.");
      setQuantity("");
      setReason("");
      onSuccess?.();
    } catch (err: unknown) {
      setMessage(err instanceof Error ? err.message : "Failed to submit adjustment.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-3 rounded-xl border border-slate-200 bg-white p-5"
    >
      <h3 className="text-base font-semibold text-slate-900">New Stock Adjustment</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        <input
          required
          type="number"
          value={warehouseId}
          onChange={(e) => setWarehouseId(e.target.value)}
          placeholder="Warehouse ID"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <input
          required
          type="number"
          value={variantId}
          onChange={(e) => setVariantId(e.target.value)}
          placeholder="Variant ID"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <input
          required
          type="number"
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
          placeholder="Quantity Delta (+/-)"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <select
          value={adjustmentType}
          onChange={(e) => setAdjustmentType(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="adjustment_in">Adjustment In</option>
          <option value="adjustment_out">Adjustment Out</option>
          <option value="cycle_count">Cycle Count</option>
          <option value="damage">Damage</option>
          <option value="shrinkage">Shrinkage</option>
        </select>
        <input
          required
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          placeholder="Reason"
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2"
        />
      </div>
      <button
        type="submit"
        disabled={submitting}
        className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
      >
        {submitting ? "Submitting..." : "Create Adjustment"}
      </button>
      {message ? <p className="text-xs text-slate-600">{message}</p> : null}
    </form>
  );
}
