"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { gstSuffix } from "@/lib/price";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiError } from "@/services/api";
import {
  addToCart,
  getWishlist,
  removeFromWishlist,
  type WishlistItem,
} from "@/services/catalog";

export default function WishlistPage() {
  const [items, setItems] = useState<WishlistItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getWishlist()
      .then(setItems)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Sign in to view wishlist."))
      .finally(() => setLoading(false));
  }, []);

  async function handleMoveToCart(variantId: number) {
    setError(null);
    try {
      await addToCart(variantId, 1);
      await removeFromWishlist(variantId);
      setItems((prev) => prev.filter((i) => i.variant_id !== variantId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not move to cart.");
    }
  }

  async function handleRemove(variantId: number) {
    await removeFromWishlist(variantId);
    setItems((prev) => prev.filter((i) => i.variant_id !== variantId));
  }

  if (loading) return <p className="py-8 text-sm text-muted-foreground">Loading wishlist...</p>;

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Wishlist</h1>
      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}
      {items.length === 0 ? (
        <Card className="text-center space-y-4">
          <p className="text-sm text-muted-foreground">No saved wishlist items.</p>
          <Link href="/shop" className={buttonVariants()}>
            Explore Shop
          </Link>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {items.map((item) => (
            <Card key={item.variant_id} className="flex items-center justify-between p-4">
              <div>
                <Link href={`/products/${item.product_slug}`} className="font-bold hover:text-primary">
                  {item.product_name}
                </Link>
                <p className="text-xs text-muted-foreground">
                  {item.title} • ₹{item.price_inr}{gstSuffix(item.gst_rate)}
                </p>
              </div>
              <div className="flex gap-2">
                <Button size="sm" onClick={() => handleMoveToCart(item.variant_id)}>
                  Move to Cart
                </Button>
                <Button size="sm" variant="ghost" onClick={() => handleRemove(item.variant_id)}>
                  Remove
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
