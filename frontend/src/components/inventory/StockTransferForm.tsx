"use client";

import { useEffect, useState } from "react";
import { inventoryApi, type InventoryTransfer } from "@/services/inventory";

export function StockTransferForm() {
  const [transfers, setTransfers] = useState<InventoryTransfer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    inventoryApi
      .listTransfers()
      .then(setTransfers)
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load transfers.");
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-slate-500">Loading stock transfers...</div>;
  if (error) return <div className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</div>;

  return (
    <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
      <h3 className="text-base font-semibold text-slate-900">Inter-Warehouse Stock Transfers</h3>
      {transfers.length === 0 ? (
        <p className="text-xs text-slate-500">No inter-warehouse transfers recorded.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">Transfer #</th>
                <th className="px-3 py-2">Source WH</th>
                <th className="px-3 py-2">Destination WH</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Dispatched</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {transfers.map((tr) => (
                <tr key={tr.id}>
                  <td className="px-3 py-2 font-mono">{tr.transfer_number}</td>
                  <td className="px-3 py-2">{tr.source_warehouse}</td>
                  <td className="px-3 py-2">{tr.destination_warehouse}</td>
                  <td className="px-3 py-2 uppercase">{tr.status}</td>
                  <td className="px-3 py-2">{tr.dispatched_at || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
