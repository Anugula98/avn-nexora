import { useState } from "react";
import { usePolling } from "@/hooks/usePolling";
import { fetchProductBySlug, type ProductVariant } from "@/services/catalog";

/**
 * Keeps price and stock of a product's variants current. Product pages are cached for a short
 * time, so it checks once when the page opens and then every 30 seconds.
 * Pass `null` as the slug to switch it off.
 */
export function useLiveStock(slug: string | null, initial: ProductVariant[]): ProductVariant[] {
  const [live, setLive] = useState<{ slug: string; variants: ProductVariant[] } | null>(null);

  usePolling(async (signal) => {
    if (!slug) return;
    const product = await fetchProductBySlug(slug, { cache: "no-store", signal });
    if (product && !signal.aborted) setLive({ slug, variants: product.variants });
  }, slug !== null, true);

  if (!live || live.slug !== slug) return initial;
  return initial.map((variant) => {
    const now = live.variants.find((item) => item.id === variant.id);
    if (!now) return { ...variant, stock_status: "out_of_stock", low_stock_count: null }; // withdrawn
    const { stock_status, low_stock_count, price_inr, mrp_inr, prior_price_inr } = now;
    return { ...variant, stock_status, low_stock_count, price_inr, mrp_inr, prior_price_inr };
  });
}
