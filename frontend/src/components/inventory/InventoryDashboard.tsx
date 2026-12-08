"use client";

import { useEffect, useState } from "react";
import {
  inventoryApi,
  type InventoryLevel,
  type InventoryReportSummary,
} from "@/services/inventory";

export function InventoryDashboard() {
  const [summary, setSummary] = useState<InventoryReportSummary | null>(null);
  const [levels, setLevels] = useState<InventoryLevel[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([inventoryApi.getReports(), inventoryApi.listLevels()])
      .then(([reportData, levelData]) => {
        setSummary(reportData);
        setLevels(levelData);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load inventory dashboard.");
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-slate-500">Loading inventory summary...</div>;
  if (error) return <div className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</div>;

  return (
    <div className="space-y-5 rounded-xl border border-slate-200 bg-white p-5">
      <h2 className="text-lg font-semibold text-slate-900">Inventory Overview</h2>
      {summary ? (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-lg bg-slate-50 p-3">
            <p className="text-xs text-slate-500">On Hand</p>
            <p className="text-xl font-semibold text-slate-900">{summary.total_on_hand_units}</p>
          </div>
          <div className="rounded-lg bg-slate-50 p-3">
            <p className="text-xs text-slate-500">Available to Sell</p>
            <p className="text-xl font-semibold text-emerald-700">
              {summary.total_available_to_sell}
            </p>
          </div>
          <div className="rounded-lg bg-slate-50 p-3">
            <p className="text-xs text-slate-500">Low Stock Lines</p>
            <p className="text-xl font-semibold text-amber-700">{summary.low_stock_count}</p>
          </div>
          <div className="rounded-lg bg-slate-50 p-3">
            <p className="text-xs text-slate-500">Out of Stock</p>
            <p className="text-xl font-semibold text-rose-700">{summary.out_of_stock_count}</p>
          </div>
        </div>
      ) : null}

      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th className="px-3 py-2">Variant ID</th>
              <th className="px-3 py-2">Warehouse</th>
              <th className="px-3 py-2">On Hand</th>
              <th className="px-3 py-2">Reserved</th>
              <th className="px-3 py-2">Available</th>
              <th className="px-3 py-2">In Transit</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {levels.map((lv) => (
              <tr key={lv.id}>
                <td className="px-3 py-2 font-mono">{lv.variant_id}</td>
                <td className="px-3 py-2">{lv.warehouse_code || lv.warehouse}</td>
                <td className="px-3 py-2">{lv.quantity_on_hand}</td>
                <td className="px-3 py-2">{lv.quantity_reserved}</td>
                <td className="px-3 py-2 font-semibold">{lv.available_to_sell}</td>
                <td className="px-3 py-2">{lv.quantity_in_transit}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
