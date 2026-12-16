"use client";

import React, { useState } from "react";
import Link from "next/link";
import { gstSuffix } from "@/lib/price";
import { addToCart, type CompatibleProductItem } from "@/services/catalog";
import { Button } from "@/components/ui/button";

export function FrequentlyBoughtTogether({ items }: { items: CompatibleProductItem[] }) {
  const actionable = items.filter((i) => i.default_variant_id !== null).slice(0, 3);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [addedIds, setAddedIds] = useState<number[]>([]);

  if (!actionable.length) return null;

  async function quickAdd(item: CompatibleProductItem) {
    if (!item.default_variant_id) return;
    setBusyId(item.id);
    try {
      await addToCart(item.default_variant_id, 1);
      setAddedIds((prev) => [...prev, item.id]);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section className="space-y-3 border-t border-border pt-6">
      <div>
        <h2 className="text-xl font-bold">Recommended Add-Ons</h2>
        <p className="text-xs text-muted-foreground">
          Commercial add-on suggestions (verify technical fitment in the compatibility table below).
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        {actionable.map((item) => {
          const isAdded = addedIds.includes(item.id);
          return (
            <div
              key={item.id}
              className="flex flex-col justify-between gap-2 rounded-lg border border-border bg-surface p-3"
            >
              <div>
                <Link
                  href={`/products/${item.slug}`}
                  className="text-sm font-semibold text-foreground hover:text-primary"
                >
                  {item.name}
                </Link>
                <p className="text-xs text-muted-foreground">
                  {item.brand_name} • ₹{item.min_price_inr}{gstSuffix(item.gst_rate)}
                </p>
              </div>
              <Button
                type="button"
                variant="outline"
                disabled={busyId === item.id || isAdded}
                onClick={() => void quickAdd(item)}
              >
                {isAdded ? "Added to Cart" : busyId === item.id ? "Adding..." : "Quick Add"}
              </Button>
            </div>
          );
        })}
      </div>
    </section>
  );
}
