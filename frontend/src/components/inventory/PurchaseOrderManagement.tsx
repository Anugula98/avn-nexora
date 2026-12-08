"use client";

import { useEffect, useState } from "react";
import { inventoryApi, type PurchaseOrder } from "@/services/inventory";

export function PurchaseOrderManagement() {
  const [orders, setOrders] = useState<PurchaseOrder[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    inventoryApi
      .listPurchaseOrders()
      .then(setOrders)
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load purchase orders.");
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-slate-500">Loading purchase orders...</div>;
  if (error) return <div className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</div>;

  return (
    <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-slate-900">Purchase Orders</h3>
        <span className="text-xs text-slate-500">{orders.length} orders</span>
      </div>
      {orders.length === 0 ? (
        <p className="text-xs text-slate-500">No purchase orders created yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">PO Number</th>
                <th className="px-3 py-2">Supplier ID</th>
                <th className="px-3 py-2">Warehouse ID</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {orders.map((po) => (
                <tr key={po.id}>
                  <td className="px-3 py-2 font-mono">{po.purchase_order_number}</td>
                  <td className="px-3 py-2">{po.supplier}</td>
                  <td className="px-3 py-2">{po.warehouse}</td>
                  <td className="px-3 py-2 uppercase">{po.status}</td>
                  <td className="px-3 py-2">{po.total_amount}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
