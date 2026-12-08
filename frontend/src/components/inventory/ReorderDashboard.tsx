"use client";

import { useEffect, useState } from "react";
import { inventoryApi, type InventoryLevel, type ReorderRule } from "@/services/inventory";

export function ReorderDashboard() {
  const [rules, setRules] = useState<ReorderRule[]>([]);
  const [levels, setLevels] = useState<InventoryLevel[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([inventoryApi.listReorderRules(), inventoryApi.listLevels()])
      .then(([ruleData, levelData]) => {
        setRules(ruleData);
        setLevels(levelData);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load reorder rules.");
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-slate-500">Loading reorder alerts...</div>;
  if (error) return <div className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</div>;

  const levelMap = new Map(levels.map((lv) => [`${lv.variant_id}:${lv.warehouse}`, lv]));

  return (
    <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
      <h3 className="text-base font-semibold text-slate-900">Reorder Rules &amp; Alerts</h3>
      {rules.length === 0 ? (
        <p className="text-xs text-slate-500">No reorder rules configured.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">Variant</th>
                <th className="px-3 py-2">Warehouse</th>
                <th className="px-3 py-2">Available</th>
                <th className="px-3 py-2">Reorder Point</th>
                <th className="px-3 py-2">Reorder Qty</th>
                <th className="px-3 py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rules.map((rule) => {
                const lv = levelMap.get(`${rule.variant_id}:${rule.warehouse}`);
                const available = lv ? lv.available_to_sell : 0;
                const needsReorder = rule.is_active && available <= rule.reorder_point;
                return (
                  <tr key={rule.id}>
                    <td className="px-3 py-2 font-mono">{rule.variant_id}</td>
                    <td className="px-3 py-2">{rule.warehouse}</td>
                    <td className="px-3 py-2">{available}</td>
                    <td className="px-3 py-2">{rule.reorder_point}</td>
                    <td className="px-3 py-2">{rule.reorder_quantity}</td>
                    <td className="px-3 py-2">
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs ${
                          needsReorder
                            ? "bg-amber-50 text-amber-800"
                            : "bg-emerald-50 text-emerald-700"
                        }`}
                      >
                        {needsReorder ? "Reorder Needed" : "Healthy"}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
