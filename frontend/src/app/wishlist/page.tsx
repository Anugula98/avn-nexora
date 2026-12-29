"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AccountHeader } from "@/components/account/AccountHeader";
import { AccountShell } from "@/components/account/AccountShell";
import { Picture } from "@/components/account/Picture";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { icons, productTypeIcons } from "@/components/ui/icons";
import { Loading, SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState, SignInNeeded } from "@/components/ui/states";
import { toast } from "@/components/ui/toast";
import { formatPrice, gstSuffix } from "@/lib/price";
import { ApiError } from "@/services/api";
import { addToCart, getWishlist, removeFromWishlist, type WishlistItem } from "@/services/catalog";

export default function WishlistPage() {
  const [items, setItems] = useState<WishlistItem[] | null>(null);
  const [problem, setProblem] = useState<"signIn" | "failed" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => getWishlist().then(
    (rows) => { setItems(rows); setProblem(null); },
    (err) => setProblem(err instanceof ApiError && [401, 403].includes(err.status) ? "signIn" : "failed"),
  ), []);
  useEffect(() => { void load(); }, [load]);

  /** Runs `act`, then takes the product off the page. */
  async function takeOff(variantId: number, act: () => Promise<unknown>, failed: string): Promise<boolean> {
    setError(null);
    setBusy(true);
    try {
      await act();
      setItems((prev) => prev && prev.filter((item) => item.variant_id !== variantId));
      return true;
    } catch (err) {
      setError(err instanceof ApiError ? err.message : failed);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function handleMoveToCart(item: WishlistItem) {
    const moved = await takeOff(item.variant_id, async () => {
      await addToCart(item.variant_id, 1);
      await removeFromWishlist(item.variant_id);
    }, "Could not move to cart.");
    if (moved) toast({ text: `Added ${item.product_name}, ${item.title} to cart.`, link: { label: "View cart", href: "/cart" } });
  }

  return (
    <AccountShell>
      <AccountHeader title="Wishlist" />
      {error && <Alert>{error}</Alert>}
      {!items ? (
        problem === "signIn" ? <SignInNeeded what="see your wishlist" />
          : problem ? <ErrorState title="Your wishlist could not be loaded" onRetry={() => void load()} />
            : <Loading label="Loading wishlist…"><SkeletonRows /></Loading>
      ) : items.length === 0 ? (
        <EmptyState icon={icons.wishlist} title="Your wishlist is empty." text="Use the heart on a product to keep it here.">
          <Link href="/shop" className={buttonVariants()}>Browse products</Link>
        </EmptyState>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {items.map((item) => {
            const inStock = item.stock_status === "in_stock";
            return (
              <li key={item.variant_id}>
                <Card className="flex h-full flex-col gap-4 sm:p-5">
                  <div className="flex flex-1 items-start gap-4">
                    <Picture src={item.image_url} icon={productTypeIcons[item.product_type] ?? icons.orders} />
                    <div className="min-w-0 flex-1 space-y-2">
                    <Link href={`/products/${encodeURIComponent(item.product_slug)}`} className="block break-words font-semibold hover:text-primary hover:underline">
                      {item.product_name}
                    </Link>
                    <p className="break-words text-sm text-muted-foreground">{item.title} · SKU {item.sku}</p>
                    <p><strong className="font-display text-xl">{formatPrice(item.price_inr)}</strong><span className="text-sm text-muted-foreground">{gstSuffix(item.gst_rate)}</span></p>
                    <Badge tone={inStock ? "success" : "neutral"}>{inStock ? "In stock" : "Out of stock"}</Badge>
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <Button className="flex-1" disabled={!inStock || busy} onClick={() => void handleMoveToCart(item)}>Move to cart</Button>
                    <Button
                      variant="ghost" size="icon" disabled={busy} aria-label={`Remove ${item.product_name}, ${item.title}`}
                      onClick={() => void takeOff(item.variant_id, () => removeFromWishlist(item.variant_id), "Could not remove the product.")}
                    >
                      <icons.remove size={20} aria-hidden="true" />
                    </Button>
                  </div>
                </Card>
              </li>
            );
          })}
        </ul>
      )}
    </AccountShell>
  );
}
