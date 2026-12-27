"use client";

import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/services/api";
import { AccessDenied, accessDeniedStatus, type DeniedStatus } from "@/components/layout/AccessDenied";
import { adminAdjustStock, adminListStock } from "@/services/catalog";

export default function AdminInventoryPage() {
  const [levels, setLevels] = useState<Awaited<ReturnType<typeof adminListStock>>>([]);
  const [variantId, setVariantId] = useState("");
  const [warehouseId, setWarehouseId] = useState("");
  const [delta, setDelta] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [denied, setDenied] = useState<DeniedStatus | null>(null);
  const [loaded, setLoaded] = useState(false);

  async function load() {
    try {
      setLevels(await adminListStock());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Inventory access requires Inventory Manager role.");
    }
  }

  useEffect(() => {
    adminListStock()
      .then(setLevels)
      .catch((err) => {
        const status = accessDeniedStatus(err);
        if (status) setDenied(status);
        else setError(err instanceof ApiError ? err.message : "Could not load stock levels.");
      })
      .finally(() => setLoaded(true));
  }, []);

  async function handleAdjust(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice("");
    try {
      const result = await adminAdjustStock({
        variant_id: Number(variantId),
        warehouse_id: Number(warehouseId),
        quantity_delta: Number(delta),
      });
      setNotice(
        result === "waiting"
          ? "The stock has not changed yet. A second person must approve a change this large, under Stock Adjustments in admin."
          : "Stock changed."
      );
      setDelta("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Stock adjustment failed.");
    }
  }

  if (denied) return <AccessDenied title="Inventory Management Cockpit" status={denied} />;

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Inventory Management Cockpit</h1>
      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}
      <p role="status" className="font-semibold empty:hidden">{notice}</p>
      <Card className="p-4">
        <form onSubmit={handleAdjust} className="grid gap-3 md:grid-cols-4 items-end">
          <div>
            <Label htmlFor="inv-var">Variant ID</Label>
            <Input id="inv-var" required value={variantId} onChange={(e) => setVariantId(e.target.value)} />
          </div>
          <div>
            <Label htmlFor="inv-wh">Warehouse ID</Label>
            <Input id="inv-wh" required value={warehouseId} onChange={(e) => setWarehouseId(e.target.value)} />
          </div>
          <div>
            <Label htmlFor="inv-delta">Quantity Delta</Label>
            <Input id="inv-delta" required value={delta} onChange={(e) => setDelta(e.target.value)} />
          </div>
          <Button type="submit">Adjust Stock</Button>
        </form>
      </Card>
      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-left text-sm">
          <thead className="bg-muted">
            <tr>
              <th className="p-3">Variant ID</th>
              <th className="p-3">Warehouse</th>
              <th className="p-3">On Hand</th>
              <th className="p-3">Reserved</th>
              <th className="p-3">Available</th>
            </tr>
          </thead>
          <tbody>
            {!loaded && (
              <tr>
                <td colSpan={5} role="status" className="p-3 text-muted-foreground">Loading stock levels…</td>
              </tr>
            )}
            {loaded && !error && levels.length === 0 && (
              <tr>
                <td colSpan={5} className="p-3 text-muted-foreground">No stock levels yet. Record opening stock to start.</td>
              </tr>
            )}
            {levels.map((lvl) => (
              <tr key={lvl.id} className="border-t border-border">
                <td className="p-3">{lvl.variant_id}</td>
                <td className="p-3">{lvl.warehouse_code}</td>
                <td className="p-3">{lvl.quantity_on_hand}</td>
                <td className="p-3">{lvl.quantity_reserved}</td>
                <td className="p-3 font-bold">{lvl.available_quantity}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
