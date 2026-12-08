"use client";

import { useEffect, useState } from "react";
import { inventoryApi, type GoodsReceipt } from "@/services/inventory";

export function GoodsReceiptManagement() {
  const [receipts, setReceipts] = useState<GoodsReceipt[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    inventoryApi
      .listGoodsReceipts()
      .then(setReceipts)
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load goods receipts.");
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-slate-500">Loading goods receipts...</div>;
  if (error) return <div className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</div>;

  return (
    <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-slate-900">Goods Receipts (GRN)</h3>
        <span className="text-xs text-slate-500">{receipts.length} receipts</span>
      </div>
      {receipts.length === 0 ? (
        <p className="text-xs text-slate-500">No goods receipts recorded yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">GRN #</th>
                <th className="px-3 py-2">PO ID</th>
                <th className="px-3 py-2">Warehouse ID</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Received At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {receipts.map((grn) => (
                <tr key={grn.id}>
                  <td className="px-3 py-2 font-mono">{grn.receipt_number}</td>
                  <td className="px-3 py-2">{grn.purchase_order}</td>
                  <td className="px-3 py-2">{grn.warehouse}</td>
                  <td className="px-3 py-2 uppercase">{grn.status}</td>
                  <td className="px-3 py-2">{new Date(grn.received_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
