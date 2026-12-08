"use client";

import { useEffect, useState } from "react";
import { inventoryApi, type Warehouse, type WarehouseLocation } from "@/services/inventory";

export function WarehouseDashboard() {
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [locations, setLocations] = useState<WarehouseLocation[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([inventoryApi.listWarehouses(), inventoryApi.listLocations()])
      .then(([whs, locs]) => {
        setWarehouses(whs);
        setLocations(locs);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to load warehouse data.");
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-sm text-slate-500">Loading warehouses...</div>;
  if (error) return <div className="rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</div>;

  return (
    <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-slate-900">Warehouses &amp; Locations</h2>
        <span className="text-xs text-slate-500">
          {warehouses.length} warehouses / {locations.length} bins
        </span>
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        {warehouses.map((wh) => {
          const whLocations = locations.filter((l) => l.warehouse === wh.id);
          return (
            <div key={wh.id} className="rounded-lg border border-slate-200 p-4">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-semibold text-slate-700">{wh.code}</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-xs ${
                    wh.is_active ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {wh.is_active ? "Active" : "Inactive"}
                </span>
              </div>
              <p className="mt-1 text-sm font-medium text-slate-900">{wh.name}</p>
              <p className="text-xs text-slate-500">
                {[wh.city, wh.state].filter(Boolean).join(", ") || "Location unassigned"}
              </p>
              <p className="mt-2 text-xs text-slate-600">{whLocations.length} configured bins</p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
