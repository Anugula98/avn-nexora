"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { hasGst } from "@/lib/price";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiError } from "@/services/api";
import { addToCart, getCart, removeFromCart, saveCartItemForLater, type CartSummary } from "@/services/catalog";

export default function CartPage() {
  const [cart, setCart] = useState<CartSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState<number | null>(null);

  useEffect(() => {
    getCart()
      .then(setCart)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Could not load cart.")
      );
  }, []);

  async function handleQty(variantId: number, quantity: number) {
    setError(null);
    try {
      setCart(await addToCart(variantId, quantity));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update quantity.");
    }
  }

  async function handleRemove(variantId: number) {
    setError(null);
    try {
      setCart(await removeFromCart(variantId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not remove item.");
    }
  }

  async function handleSave(variantId: number) {
    setNotice("");
    setError(null);
    setSaving(variantId);
    try {
      setCart(await saveCartItemForLater(variantId));
      setNotice("Item moved to your wishlist.");
    } catch (err) {
      setError(err instanceof ApiError && [401, 403].includes(err.status)
        ? "Sign in to save an item for later." : "Could not save the item for later.");
    } finally {
      setSaving(null);
    }
  }

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Shopping Cart</h1>
      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}
      {notice && <p className="text-sm" role="status">{notice} <Link href="/wishlist" className="font-semibold text-primary underline">View wishlist</Link></p>}
      {cart?.warnings.map((w, i) => (
        <div key={i} role="status" className="rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-sm">
          {w}
        </div>
      ))}

      {!cart ? (
        !error && <p role="status" className="text-sm text-muted-foreground">Loading cart...</p>
      ) : cart.items.length === 0 ? (
        <Card className="text-center space-y-4">
          <p className="text-sm text-muted-foreground">Your cart is empty.</p>
          <Link href="/shop" className="store-button">Browse Catalog</Link>
        </Card>
      ) : (
        <div className="space-y-4">
          {cart.items.map((item) => (
            <Card key={item.variant_id} className="flex flex-wrap items-center justify-between gap-4 p-4">
              <div>
                <Link href={`/products/${item.product_slug}`} className="font-bold text-foreground hover:text-primary">
                  {item.product_name}
                </Link>
                <p className="text-xs text-muted-foreground">
                  {item.title} • SKU {item.sku} • ₹{item.unit_price_inr}
                  {hasGst(item.gst_rate) && ` + ${Number(item.gst_rate)}% GST`}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <input
                  type="number"
                  min={1}
                  max={10}
                  aria-label={`Quantity for ${item.sku}`}
                  value={item.quantity}
                  onChange={(e) => handleQty(item.variant_id, Math.max(1, Number(e.target.value) || 1))}
                  className="h-9 w-16 rounded border border-border bg-surface px-2 text-sm"
                />
                <span className="font-bold">₹{item.line_total_inr}</span>
                <Button variant="ghost" size="sm" disabled={saving !== null} onClick={() => handleSave(item.variant_id)}>
                  {saving === item.variant_id ? "Saving…" : "Save for later"}
                </Button>
                <Button variant="ghost" size="sm" disabled={saving !== null} onClick={() => handleRemove(item.variant_id)}>
                  Remove
                </Button>
              </div>
            </Card>
          ))}
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-border bg-surface p-4">
            <div>
              <span className="text-lg font-bold">Subtotal: </span>
              <span className="text-xl font-bold text-primary">₹{cart.subtotal_inr}</span>
              <p className="text-xs text-muted-foreground">{cart.items.some((item) => hasGst(item.gst_rate)) ? "GST and shipping are" : "Shipping is"} added at checkout.</p>
            </div>
            <Link href="/checkout" className={buttonVariants({ size: "lg" })}>
              Proceed to Checkout
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
