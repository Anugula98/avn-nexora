"use client";

import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, apiRequest } from "@/services/api";
import { AccessDenied, accessDeniedStatus, type DeniedStatus } from "@/components/layout/AccessDenied";

interface CouponItem {
  id: number;
  code: string;
  discount_type: string;
  value: string;
  min_cart_value_inr: string;
  times_redeemed: number;
  total_limit: number | null;
  is_active: boolean;
}

export default function AdminMarketingPage() {
  const [coupons, setCoupons] = useState<CouponItem[]>([]);
  const [code, setCode] = useState("");
  const [discountType, setDiscountType] = useState("percentage");
  const [value, setValue] = useState("10.00");
  const [minCart, setMinCart] = useState("0.00");
  const [error, setError] = useState<string | null>(null);
  const [denied, setDenied] = useState<DeniedStatus | null>(null);
  const [loaded, setLoaded] = useState(false);

  async function load() {
    try {
      setCoupons(await apiRequest<CouponItem[]>("/admin/promotions/coupons/"));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Marketing role required.");
    }
  }

  useEffect(() => {
    apiRequest<CouponItem[]>("/admin/promotions/coupons/")
      .then(setCoupons)
      .catch((err) => {
        const status = accessDeniedStatus(err);
        if (status) setDenied(status);
        else setError(err instanceof ApiError ? err.message : "Could not load coupons.");
      })
      .finally(() => setLoaded(true));
  }, []);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const now = new Date();
    const nextMonth = new Date(now.getTime() + 30 * 86400 * 1000);
    try {
      await apiRequest("/admin/promotions/coupons/", {
        method: "POST",
        body: JSON.stringify({
          code,
          discount_type: discountType,
          value,
          min_cart_value_inr: minCart,
          valid_from: now.toISOString(),
          valid_until: nextMonth.toISOString(),
        }),
      });
      setCode("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create coupon.");
    }
  }

  if (denied) return <AccessDenied title="Marketing Cockpit — Coupons" status={denied} />;

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Marketing Cockpit — Coupons</h1>
      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}
      <Card className="p-4">
        <form onSubmit={handleCreate} className="grid gap-3 md:grid-cols-5 items-end">
          <div>
            <Label htmlFor="cpn-code">Code</Label>
            <Input id="cpn-code" required value={code} onChange={(e) => setCode(e.target.value)} placeholder="NEXORA10" />
          </div>
          <div>
            <Label htmlFor="cpn-type">Type</Label>
            <select
              id="cpn-type"
              value={discountType}
              onChange={(e) => setDiscountType(e.target.value)}
              className="h-10 w-full rounded-md border border-border bg-surface px-3 text-sm"
            >
              <option value="percentage">Percentage</option>
              <option value="fixed_amount">Fixed Amount (INR)</option>
              <option value="free_shipping">Free Shipping</option>
            </select>
          </div>
          <div>
            <Label htmlFor="cpn-val">Value</Label>
            <Input id="cpn-val" required value={value} onChange={(e) => setValue(e.target.value)} />
          </div>
          <div>
            <Label htmlFor="cpn-min">Min Cart (INR)</Label>
            <Input id="cpn-min" required value={minCart} onChange={(e) => setMinCart(e.target.value)} />
          </div>
          <Button type="submit">Create Coupon</Button>
        </form>
      </Card>
      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-left text-sm">
          <thead className="bg-muted">
            <tr>
              <th className="p-3">Code</th>
              <th className="p-3">Type</th>
              <th className="p-3">Value</th>
              <th className="p-3">Min Cart</th>
              <th className="p-3">Redeemed</th>
            </tr>
          </thead>
          <tbody>
            {!loaded && (
              <tr>
                <td colSpan={6} role="status" className="p-3 text-muted-foreground">Loading coupons…</td>
              </tr>
            )}
            {loaded && !error && coupons.length === 0 && (
              <tr>
                <td colSpan={6} className="p-3 text-muted-foreground">No coupons yet.</td>
              </tr>
            )}
            {coupons.map((c) => (
              <tr key={c.id} className="border-t border-border">
                <td className="p-3 font-mono font-bold">{c.code}</td>
                <td className="p-3">{c.discount_type}</td>
                <td className="p-3">{c.value}</td>
                <td className="p-3">₹{c.min_cart_value_inr}</td>
                <td className="p-3">{c.times_redeemed}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
