"use client";

import { useEffect, useState } from "react";
import { inventoryApi, type InventoryMovement } from "@/services/inventory";

export function InventoryMovementHistory() {
  const [movements, setMovements] = useState<InventoryMovement[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    inventoryApi
      .listMovements()
      .then(setMovements)
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load movement ledger.");
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-slate-500">Loading movement history...</div>;
  if (error) return <div className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</div>;

  return (
    <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
      <h3 className="text-base font-semibold text-slate-900">Inventory Movement Ledger</h3>
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th className="px-3 py-2">Variant</th>
              <th className="px-3 py-2">Type</th>
              <th className="px-3 py-2">Quantity</th>
              <th className="px-3 py-2">Reference</th>
              <th className="px-3 py-2">Notes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {movements.map((mv) => (
              <tr key={mv.id}>
                <td className="px-3 py-2 font-mono">{mv.variant_id}</td>
                <td className="px-3 py-2 uppercase">{mv.movement_type}</td>
                <td className="px-3 py-2 font-semibold">
                  {mv.quantity > 0 ? `+${mv.quantity}` : mv.quantity}
                </td>
                <td className="px-3 py-2 font-mono">
                  {mv.reference_type ? `${mv.reference_type}:${mv.reference_id}` : "—"}
                </td>
                <td className="px-3 py-2">{mv.notes || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
