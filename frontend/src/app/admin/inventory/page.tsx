"use client";

import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/services/api";
import { adminAdjustStock, adminListStock } from "@/services/catalog";

export default function AdminInventoryPage() {
  const [levels, setLevels] = useState<Awaited<ReturnType<typeof adminListStock>>>([]);
  const [variantId, setVariantId] = useState("");
  const [warehouseId, setWarehouseId] = useState("");
  const [delta, setDelta] = useState("");
  const [error, setError] = useState<string | null>(null);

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
      .catch((err) =>
        setError(
          err instanceof ApiError ? err.message : "Inventory access requires Inventory Manager role."
        )
      );
  }, []);

  async function handleAdjust(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await adminAdjustStock({
        variant_id: Number(variantId),
        warehouse_id: Number(warehouseId),
        quantity_delta: Number(delta),
      });
      setDelta("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Stock adjustment failed.");
    }
  }

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Inventory Management Cockpit</h1>
      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-400">
          {error}
        </div>
      )}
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
