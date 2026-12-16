"use client";

import { discountFromMrp, formatInr, hasGst, priceWithGst } from "@/lib/price";
import React, { useId, useRef, useState } from "react";
import { useCanRun3D } from "@/hooks/useCanRun3D";
import { useHydrated } from "@/hooks/useHydrated";
import { useLiveStock } from "@/hooks/useLiveStock";
import dynamic from "next/dynamic";
import Link from "next/link";
import { Package, Rotate3d, X, ZoomIn } from "lucide-react";
import { useRouter } from "next/navigation";
import { FallbackImage } from "@/components/media/FallbackImage";
import { Button } from "@/components/ui/button";
import { ApiError, resolvePublicBackendUrl } from "@/services/api";
import { addToCart, addToWishlist, type Product } from "@/services/catalog";
import { product3DView } from "@/lib/filament";

const loading3D = () => (
  <p role="status" className="grid h-full place-items-center bg-muted text-sm text-muted-foreground">Loading 3D view…</p>
);
// three.js is downloaded only when a visitor opens the 3D view.
const ProductViewer3D = dynamic(() => import("./ProductViewer3D"), { ssr: false, loading: loading3D });
const MaterialPreview3D = dynamic(() => import("./MaterialPreview3D"), { ssr: false, loading: loading3D });


export function ProductInteractive({ product, preview = false }: { product: Product; preview?: boolean }) {
  const router = useRouter();
  const qtyId = useId();
  // False in the server HTML, true once hydrated: a click before hydration would be silently lost.
  const hydrated = useHydrated();
  const zoom = useRef<HTMLDialogElement>(null);
  const [selectedId, setSelectedId] = useState<number>(product.variants[0]?.id ?? 0);
  const minOrderQty = Math.max(1, product.min_order_quantity ?? 1);
  const [quantity, setQuantity] = useState<number>(minOrderQty);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);

  const variants = useLiveStock(preview ? null : product.slug, product.variants);
  const selected = variants.find((v) => v.id === selectedId) || variants[0];
  const [imageId, setImageId] = useState<number | null>(null);
  const variantImage = product.media.find((media) => media.variant_id === selected?.id);
  const primaryImage = product.media.find((media) => media.is_primary) ?? product.media[0];
  const activeImage = product.media.find((media) => media.id === imageId) ?? variantImage ?? primaryImage;
  const fallbackImageUrl = product.image_url ? resolvePublicBackendUrl(product.image_url) : "";
  const activeImageSrc = activeImage
    ? resolvePublicBackendUrl(activeImage.medium_url || activeImage.image_url)
    : fallbackImageUrl;
  const activeFullSrc = activeImage
    ? resolvePublicBackendUrl(activeImage.image_url)
    : fallbackImageUrl;
  const activeAlt = activeImage?.alt_text || product.name;
  const discountPct = selected
    ? discountFromMrp(selected.price_inr, selected.gst_rate, selected.mrp_inr)
    : 0;
  const view3D = preview ? null : product3DView(product, selected);
  const can3D = useCanRun3D(view3D !== null);
  const [wants3D, setWants3D] = useState(false);
  const show3D = wants3D && can3D && view3D !== null;
  const Title = preview ? "h2" : "h1";

  async function handleAddToCart(buyNow = false) {
    if (!selected) return;
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await addToCart(selected.id, quantity);
      if (buyNow) router?.push("/checkout");
      else setStatusMsg(`Added ${selected.sku} to cart.`);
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
        <div className="relative flex aspect-[4/3] items-center justify-center overflow-hidden rounded-md border border-border bg-muted">
          {activeImageSrc ? (
            <button type="button" className="relative h-full w-full" inert={show3D} aria-label="Enlarge product image" onClick={() => zoom.current?.showModal()}>
              <FallbackImage fallback={<Package size={42} className="mx-auto text-muted-foreground" aria-hidden="true" />} src={activeImageSrc} alt={activeAlt} className="h-full w-full object-contain" />
              <span className="absolute bottom-3 right-3 rounded bg-surface p-2"><ZoomIn size={20} aria-hidden="true" /></span>
            </button>
          ) : (
            <Package size={42} className="text-muted-foreground" aria-hidden="true" />
          )}
          {show3D && (
            <div className="absolute inset-0">
              {view3D.kind === "model" ? (
                <ProductViewer3D url={view3D.url} name={product.name} />
              ) : (
                <MaterialPreview3D
                  shape={view3D.shape} colour={view3D.colour} finish={view3D.finish}
                  label={`3D colour preview: ${selected?.title ?? product.name}`}
                />
              )}
            </div>
          )}
        </div>
        {activeFullSrc && (
          <dialog ref={zoom} aria-label={product.name} className="store-dialog">
            <form method="dialog" className="mb-2 flex justify-end">
              <button aria-label="Close enlarged image" className="store-icon"><X size={20} aria-hidden="true" /></button>
            </form>
            <FallbackImage fallback={<p className="p-8 text-center text-sm text-muted-foreground">This picture is not available right now.</p>} src={activeFullSrc} loading="lazy" alt={activeAlt} className="max-h-[72vh] w-full object-contain" />
          </dialog>
        )}
        {(product.media.length > 1 || can3D) && (
          <div className="flex flex-wrap gap-2">
            {product.media.map((m, index) => (
              <button
                key={m.id}
                type="button"
                aria-label={m.alt_text || `Product image ${index + 1}`}
                aria-pressed={!show3D && m.id === activeImage?.id}
                onClick={() => { setImageId(m.id); setWants3D(false); }}
                className="h-16 w-16 overflow-hidden rounded border border-border bg-muted aria-pressed:border-primary"
              >
                <FallbackImage fallback={<Package size={22} className="mx-auto text-muted-foreground" aria-hidden="true" />} src={resolvePublicBackendUrl(m.thumb_url || m.image_url)} alt="" className="h-full w-full object-cover" />
              </button>
            ))}
            {can3D && (
              <button
                type="button" aria-label="3D view" aria-pressed={show3D} onClick={() => setWants3D(!show3D)}
                className="grid h-16 w-16 place-items-center content-center gap-0.5 rounded border border-border bg-surface text-xs font-bold text-foreground aria-pressed:border-primary aria-pressed:text-primary"
              >
                <Rotate3d size={22} aria-hidden="true" />3D
              </button>
            )}
          </div>
        )}
      </div>

      <div className="space-y-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-primary">
            {product.brand_name} • {product.category_name}
          </p>
          <Title className="mt-1 text-3xl font-bold tracking-tight text-foreground">{product.name}</Title>
          <p className="mt-2 text-sm text-muted-foreground">{product.short_description}</p>
        </div>

        {selected && (
          <div className="rounded-lg border border-border bg-surface p-4 space-y-2">
            <div className="flex items-baseline justify-between gap-2">
              <div className="flex flex-wrap items-baseline gap-2">
                <span className="text-2xl font-bold text-foreground">₹{selected.price_inr}</span>
                {hasGst(selected.gst_rate) && <span className="text-sm text-muted-foreground">+ GST</span>}
                {discountPct > 0 && (
                  <>
                    <span className="text-sm text-muted-foreground">MRP <s>₹{selected.mrp_inr}</s></span>
                    <span className="rounded bg-emerald-600 px-2 py-0.5 text-xs font-bold text-white">
                      {discountPct}% OFF
                    </span>
                  </>
                )}
              </div>
              <span
                aria-live="polite"
                className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold ${
                  selected.stock_status === "in_stock"
                    ? "bg-primary/15 text-primary"
                    : "bg-muted text-muted-foreground"
                }`}
              >
                {selected.stock_status === "in_stock" ? "In Stock" : "Out of Stock"}
              </span>
            </div>
            {hasGst(selected.gst_rate) && (
              <p className="text-sm text-foreground">
                {formatInr(priceWithGst(selected.price_inr, selected.gst_rate))} including{" "}
                {Number(selected.gst_rate)}% GST
              </p>
            )}
            <p className="text-xs text-muted-foreground">
              SKU: <span className="font-mono text-foreground">{selected.sku}</span>
              {hasGst(selected.gst_rate) && ` • GST ${selected.gst_rate}%`} • HSN {selected.hsn_code}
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
                  onClick={() => { setSelectedId(v.id); setImageId(null); }}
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

        {selected?.resolved_attributes &&
          selected.resolved_attributes.some((a) => a.source === "variant" || a.is_variant_attribute) && (
            <div className="rounded-md border border-border bg-muted/40 p-3 space-y-1.5">
              <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Variant Specifications
              </p>
              <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
                {selected.resolved_attributes
                  .filter((a) => a.source === "variant" || a.is_variant_attribute)
                  .map((a) => (
                    <div key={a.code} className="flex justify-between gap-2">
                      <dt className="text-muted-foreground">{a.name}</dt>
                      <dd className="font-medium text-foreground">
                        {a.value} {a.unit}
                      </dd>
                    </div>
                  ))}
              </dl>
            </div>
          )}

        <div className="flex flex-wrap items-center gap-3 pt-2">
          <label htmlFor={qtyId} className="sr-only">
            Quantity
          </label>
          <input
            id={qtyId}
            type="number"
            min={minOrderQty}
            max={100}
            value={quantity}
            onChange={(e) => setQuantity(Math.max(minOrderQty, Math.min(100, Math.trunc(Number(e.target.value)) || minOrderQty)))}
            className="h-10 w-20 rounded-md border border-border bg-surface px-3 text-sm text-foreground"
          />
          <Button
            type="button"
            disabled={!hydrated || busy || !selected || selected.stock_status !== "in_stock"}
            onClick={() => void handleAddToCart()}
          >
            {busy ? "Reserving..." : "Add to Cart"}
          </Button>
          {!preview && <Button type="button" variant="outline" disabled={!hydrated || busy || selected?.stock_status !== "in_stock"} onClick={() => void handleAddToCart(true)}>Buy Now</Button>}
          <Button type="button" variant="outline" onClick={handleAddToWishlist} disabled={!selected}>
            Save to Wishlist
          </Button>
          <Link href={`/compare?ids=${product.id}`} className="store-button store-button-secondary">Compare</Link>
          {!preview && <Link href="/b2b#enterprise-enquiry" className="text-sm font-semibold text-primary underline">Bulk enquiry</Link>}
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
          <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
            {errorMsg}
          </div>
        )}
      </div>
    </div>
  );
}
