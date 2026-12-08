"use client";

import { useEffect, useState } from "react";
import { inventoryApi, type Supplier } from "@/services/inventory";

export function SupplierManagement() {
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    inventoryApi
      .listSuppliers()
      .then(setSuppliers)
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load suppliers.");
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-slate-500">Loading suppliers...</div>;
  if (error) return <div className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</div>;

  return (
    <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-semibold text-slate-900">Suppliers</h3>
        <span className="text-xs text-slate-500">{suppliers.length} suppliers</span>
      </div>
      {suppliers.length === 0 ? (
        <p className="text-xs text-slate-500">No suppliers registered yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2">Code</th>
                <th className="px-3 py-2">Name</th>
                <th className="px-3 py-2">GSTIN</th>
                <th className="px-3 py-2">Lead Time</th>
                <th className="px-3 py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {suppliers.map((sup) => (
                <tr key={sup.id}>
                  <td className="px-3 py-2 font-mono">{sup.code || "—"}</td>
                  <td className="px-3 py-2 font-medium">{sup.name}</td>
                  <td className="px-3 py-2 font-mono">{sup.gstin || "—"}</td>
                  <td className="px-3 py-2">{sup.lead_time_days} days</td>
                  <td className="px-3 py-2">{sup.is_active ? "Active" : "Inactive"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
