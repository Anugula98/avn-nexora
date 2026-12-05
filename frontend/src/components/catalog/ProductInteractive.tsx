"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/services/api";
import { addToCart, addToWishlist, type Product } from "@/services/catalog";

export function ProductInteractive({ product }: { product: Product }) {
  const [selectedId, setSelectedId] = useState<number>(product.variants[0]?.id ?? 0);
  const [quantity, setQuantity] = useState<number>(1);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);

  const selected = product.variants.find((v) => v.id === selectedId) || product.variants[0];
  const primaryImg = product.media.find((m) => m.is_primary) || product.media[0];
  const [activeImg, setActiveImg] = useState<string>(primaryImg?.medium_url || primaryImg?.image_url || "");

  async function handleAddToCart() {
    if (!selected) return;
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await addToCart(selected.id, quantity);
      setStatusMsg(`Added ${selected.sku} to cart.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Could not add to cart.");
    } finally {
      setBusy(false);
    }
  }

  async function handleAddToWishlist() {
    if (!selected) return;
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await addToWishlist(selected.id);
      setStatusMsg(`Saved ${selected.sku} to wishlist.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.message : "Sign in to save to wishlist.");
    }
  }

  return (
    <div className="grid gap-8 md:grid-cols-2">
      <div className="space-y-3">
        <div className="flex h-80 items-center justify-center overflow-hidden rounded-lg border border-border bg-muted">
          {activeImg ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={activeImg} alt={product.name} className="h-full w-full object-contain" />
          ) : (
            <span className="text-sm uppercase tracking-wider text-muted-foreground">
              {product.product_type.replace("_", " ")}
            </span>
          )}
        </div>
        {product.media.length > 1 && (
          <div className="flex gap-2">
            {product.media.map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setActiveImg(m.medium_url || m.image_url)}
                className="h-16 w-16 overflow-hidden rounded border border-border bg-muted"
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={m.thumb_url || m.image_url} alt={m.alt_text} className="h-full w-full object-cover" />
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="space-y-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-primary">
            {product.brand_name} • {product.category_name}
          </p>
          <h1 className="mt-1 text-3xl font-bold text-foreground">{product.name}</h1>
          <p className="mt-2 text-sm text-muted-foreground">{product.short_description}</p>
        </div>

        {selected && (
          <div className="rounded-lg border border-border bg-surface p-4 space-y-2">
            <div className="flex items-baseline justify-between">
              <span className="text-2xl font-bold text-foreground">₹{selected.price_inr}</span>
              <span
                className={`rounded-full px-3 py-1 text-xs font-semibold ${
                  selected.stock_status === "in_stock"
                    ? "bg-primary/15 text-primary"
                    : "bg-muted text-muted-foreground"
                }`}
              >
                {selected.stock_status === "in_stock" ? "In Stock" : "Out of Stock"}
              </span>
            </div>
            <p className="text-xs text-muted-foreground">
              SKU: <span className="font-mono text-foreground">{selected.sku}</span> • GST{" "}
              {selected.gst_rate}% • HSN {selected.hsn_code}
            </p>
            {selected.low_stock_count !== null && (
              <p className="text-xs font-medium text-amber-400">
                Only {selected.low_stock_count} left in stock
              </p>
            )}
          </div>
        )}

        {product.variants.length > 0 && (
          <div className="space-y-2">
            <p className="text-sm font-semibold text-foreground">Select Variant</p>
            <div className="flex flex-wrap gap-2">
              {product.variants.map((v) => (
                <button
                  key={v.id}
                  type="button"
                  aria-pressed={v.id === selected?.id}
                  onClick={() => setSelectedId(v.id)}
                  className={`inline-flex items-center gap-2 rounded-md border px-3 py-2 text-xs font-semibold transition-colors ${
                    v.id === selected?.id
                      ? "border-primary bg-primary/10 text-foreground"
                      : "border-border bg-surface text-muted-foreground hover:text-foreground"
                  }`}
                >
                  {v.colour_hex && (
                    <span
                      className="inline-block h-3.5 w-3.5 rounded-full border border-border"
                      style={{ backgroundColor: v.colour_hex }}
                    />
                  )}
                  <span>{v.title}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-3 pt-2">
          <label htmlFor="qty" className="sr-only">
            Quantity
          </label>
          <input
            id="qty"
            type="number"
            min={1}
            max={10}
            value={quantity}
            onChange={(e) => setQuantity(Math.max(1, Math.min(10, Number(e.target.value) || 1)))}
            className="h-10 w-20 rounded-md border border-border bg-surface px-3 text-sm text-foreground"
          />
          <Button
            type="button"
            disabled={busy || !selected || selected.stock_status !== "in_stock"}
            onClick={handleAddToCart}
          >
            {busy ? "Reserving..." : "Add to Cart"}
          </Button>
          <Button type="button" variant="outline" onClick={handleAddToWishlist}>
            Save to Wishlist
          </Button>
          <Link href={`/compare?ids=${product.id}`}>
            <Button type="button" variant="ghost">
              Compare
            </Button>
          </Link>
        </div>

        {statusMsg && (
          <div role="status" className="rounded-md border border-primary/40 bg-primary/10 p-3 text-sm">
            {statusMsg}{" "}
            <Link href="/cart" className="font-semibold text-primary underline">
              View Cart
            </Link>
          </div>
        )}
        {errorMsg && (
          <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-400">
            {errorMsg}
          </div>
        )}
      </div>
    </div>
  );
}
