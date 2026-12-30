"use client";

import Link from "next/link";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { cartToast } from "@/components/ui/cartToast";
import { useHydrated } from "@/hooks/useHydrated";
import { formatPrice, gstSuffix, priceWithGst } from "@/lib/price";
import { ApiError } from "@/services/api";
import { addToCart, type CompatibleProductItem } from "@/services/catalog";

export function FrequentlyBoughtTogether({ items }: { items: CompatibleProductItem[] }) {
  const shown = items.filter((item) => item.default_variant_id !== null).slice(0, 3);
  const hydrated = useHydrated();
  const [busyId, setBusyId] = useState<number | null>(null);
  const [addedIds, setAddedIds] = useState<number[]>([]);
  const [error, setError] = useState<string | null>(null);

  if (!shown.length) return null;

  async function add(item: CompatibleProductItem) {
    if (!item.default_variant_id) return;
    setBusyId(item.id);
    setError(null);
    try {
      const cart = await addToCart(item.default_variant_id, 1);
      setAddedIds((ids) => [...ids, item.id]);
      cartToast(cart, item.default_variant_id, [item.name]);
    } catch (problem) {
      setError(`${item.name}: ${problem instanceof ApiError ? problem.message : "could not be added to the cart."}`);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section className="space-y-5 border-t border-border pt-8">
      <div>
        <h2 className="text-2xl font-bold">Goes well with this</h2>
        <p className="mt-1 text-muted-foreground">Check the compatibility table below before you order.</p>
      </div>
      {error && <Alert>{error}</Alert>}
      <ul className="grid gap-4 md:grid-cols-3">
        {shown.map((item) => {
          const added = addedIds.includes(item.id);
          return (
            <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface p-4">
              <div className="min-w-0 text-sm">
                <Link href={`/products/${item.slug}`} className="text-base font-semibold hover:text-primary hover:underline">{item.name}</Link>
                <p className="text-muted-foreground">{item.brand_name}</p>
                <p><b className="font-semibold">{formatPrice(priceWithGst(item.min_price_inr, item.gst_rate))}</b><span className="text-muted-foreground">{gstSuffix(item.gst_rate)}</span></p>
              </div>
              <Button variant="outline" loading={busyId === item.id} disabled={!hydrated || added} onClick={() => void add(item)}>
                {added && <icons.done size={16} aria-hidden="true" />}
                {added ? "Added" : busyId === item.id ? "Adding…" : "Add"}
                <span className="sr-only"> {item.name}{added ? "" : " to cart"}</span>
              </Button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
