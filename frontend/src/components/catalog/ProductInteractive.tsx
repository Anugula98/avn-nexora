"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useRef, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { Price } from "@/components/ui/price";
import { QuantityStepper } from "@/components/ui/quantity-stepper";
import { Swatches } from "@/components/ui/swatches";
import { toast } from "@/components/ui/toast";
import { useHydrated } from "@/hooks/useHydrated";
import { useLiveStock } from "@/hooks/useLiveStock";
import { useWishlist } from "@/hooks/useWishlist";
import { formatDate } from "@/lib/date";
import { formatPrice, gstSuffix, hasGst } from "@/lib/price";
import { warrantyText } from "@/lib/warranty";
import { cn } from "@/lib/utils";
import { ApiError, apiRequest, withQuery } from "@/services/api";
import { addToCart, type Product } from "@/services/catalog";
import type { DeliveryEstimate } from "@/services/responses";
import { BuyBar } from "./BuyBar";
import { mapProduct } from "./mapProduct";
import { ProductPhotos } from "./ProductPhotos";

/** Pictures, variant choice and buying. `preview` is the smaller version in the quick view. */
export function ProductInteractive({ product, preview = false }: { product: Product; preview?: boolean }) {
  const router = useRouter();
  // False in the server HTML, true once hydrated: a click before hydration would be silently lost.
  const hydrated = useHydrated();
  const buttons = useRef<HTMLDivElement>(null);
  const messages = useRef<HTMLDivElement>(null);
  const [selectedId, setSelectedId] = useState(
    (product.variants.find((variant) => variant.stock_status === "in_stock") ?? product.variants[0])?.id,
  );
  const minimum = Math.max(1, product.min_order_quantity ?? 1);
  const [quantity, setQuantity] = useState(minimum);
  const [added, setAdded] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<"cart" | "buy" | null>(null);
  const [pinInput, setPinInput] = useState("");
  const [checkingPin, setCheckingPin] = useState(false);
  const [pinEstimate, setPinEstimate] = useState<DeliveryEstimate | null>(null);
  const [pinError, setPinError] = useState("");
  const wishlist = useWishlist();

  const variants = useLiveStock(preview ? null : product.slug, product.variants);
  const selected = variants.find((variant) => variant.id === selectedId) ?? variants[0];
  const inStock = selected?.stock_status === "in_stock";
  const card = useMemo(() => mapProduct(product), [product]);
  const look = card.variants.find((variant) => variant.id === selected?.id);
  // Circles need one variant per colour. Two sizes of the same red would look the same.
  const asSwatches = card.hasColours && new Set(variants.map((variant) => variant.colour)).size === variants.length;
  // What sets this variant apart. Values that all variants share are in the specifications table.
  const listed = new Set([...product.grouped_specifications?.flatMap((group) => group.attributes) ?? [], ...product.attributes ?? []].map((item) => item.code));
  const details = selected?.resolved_attributes?.filter((item) => (item.source === "variant" || item.is_variant_attribute) && (
    !listed.has(item.code) || variants.some((variant) =>
      variant.resolved_attributes?.some((other) => other.code === item.code && other.value !== item.value))
  )) ?? [];
  const isSaved = Boolean(selected) && wishlist.saved.includes(selected.id);
  const Title = preview ? "h2" : "h1";

  async function checkPin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = pinInput.trim();
    if (!/^\d{6}$/.test(cleaned)) {
      setPinError("Enter a valid 6-digit PIN code.");
      setPinEstimate(null);
      return;
    }
    setCheckingPin(true);
    setPinError("");
    try {
      const data = await apiRequest<DeliveryEstimate>(
        withQuery("/shipping/estimate/", {
          pin_code: cleaned,
          lead_time_days: product.lead_time_days || 0,
          weight_grams: product.weight_grams ? product.weight_grams * quantity : undefined,
        }),
      );
      setPinEstimate(data);
    } catch (failure) {
      setPinError(failure instanceof ApiError ? failure.message : "Could not check delivery for this PIN code.");
      setPinEstimate(null);
    } finally {
      setCheckingPin(false);
    }
  }

  function select(id: string | number) {
    setSelectedId(Number(id));
    setAdded(null);
    setError(null);
    wishlist.clearError();
  }

  async function add(from: "panel" | "bar" | "buy") {
    if (!selected) return;
    setBusy(from === "buy" ? "buy" : "cart");
    setError(null);
    setAdded(null);
    const text = `Added ${selected.sku} to cart.`;
    try {
      await addToCart(selected.id, quantity);
      if (from === "buy") router?.push("/checkout");
      else if (from === "bar") toast({ text, link: { label: "View cart", href: "/cart" } });
      else setAdded(text);
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "Could not add to cart.");
      // The button at the bottom of the screen can be far from the message.
      if (from === "bar") setTimeout(() => messages.current?.scrollIntoView({ block: "center" }));
    } finally {
      setBusy(null);
    }
  }

  const cannotBuy = !hydrated || busy !== null || !inStock;
  return (
    <div className={cn("grid items-start gap-6", preview ? "md:grid-cols-2" : "lg:grid-cols-2 lg:gap-12")}>
      <ProductPhotos product={product} card={card} variant={look} />

      <div className="min-w-0 space-y-5">
        <div>
          <p className="text-sm font-semibold text-muted-foreground">{product.brand_name} · {product.category_name}</p>
          <Title className={cn("mt-1 font-bold tracking-tight", preview ? "text-2xl" : "text-3xl md:text-4xl")}>{product.name}</Title>
          {product.short_description && <p className="mt-3 text-muted-foreground">{product.short_description}</p>}
        </div>

        {selected && (
          <div className="space-y-3">
            <Price amount={selected.price_inr} gstRate={selected.gst_rate} mrp={selected.mrp_inr} size="large" />
            {product.delivery_from_inr && (
              <p className="text-sm text-muted-foreground">Delivery from <span className="font-semibold text-foreground">{formatPrice(product.delivery_from_inr)}</span></p>
            )}
            <div className="flex flex-wrap items-center gap-2">
              <span aria-live="polite"><Badge tone={inStock ? "success" : "neutral"}>{inStock ? "In stock" : "Out of stock"}</Badge></span>
              {selected.low_stock_count !== null && <Badge tone="warning">Only {selected.low_stock_count} left in stock</Badge>}
            </div>
            <p className="text-sm text-muted-foreground">
              SKU: <span className="font-semibold text-foreground">{selected.sku}</span>
              {hasGst(selected.gst_rate) && ` · GST ${Number(selected.gst_rate)}%`}{selected.hsn_code && ` · HSN ${selected.hsn_code}`}
            </p>
          </div>
        )}

        {selected && variants.length > 0 && (asSwatches || variants.length > 1) && (
          <div>
            <p className="text-sm text-muted-foreground">
              {asSwatches ? "Colour" : "Option"}: <b className="font-semibold text-foreground">{selected.title}</b>
            </p>
            {asSwatches ? (
              <Swatches
                size="large" label="Colour" selected={selected.id} onSelect={select}
                items={variants.map((variant) => ({
                  key: variant.id, name: variant.title, soldOut: variant.stock_status !== "in_stock",
                  hex: card.variants.find((item) => item.id === variant.id)?.hex ?? null,
                }))}
              />
            ) : (
              <div role="group" aria-label="Option" className="mt-2 flex flex-wrap gap-2">
                {variants.map((variant) => (
                  <button
                    key={variant.id} type="button" aria-pressed={variant.id === selected.id} onClick={() => select(variant.id)}
                    className="inline-flex min-h-11 items-center gap-2 rounded-md border border-input bg-surface px-3 py-2 text-left text-sm font-semibold hover:bg-muted aria-pressed:border-primary aria-pressed:ring-1 aria-pressed:ring-primary"
                  >
                    {variant.colour_hex && <span aria-hidden="true" className="size-4 shrink-0 rounded-full border border-input" style={{ backgroundColor: variant.colour_hex }} />}
                    <span>{variant.title}</span>
                    {variant.stock_status !== "in_stock" && <span className="font-normal text-muted-foreground">Out of stock</span>}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {details.length > 0 && (
          <dl className="grid gap-x-8 text-sm sm:grid-cols-2">
            {details.map((item) => (
              <div key={item.code} className="flex justify-between gap-3 border-b border-border py-2">
                <dt className="text-muted-foreground">{item.name}</dt>
                <dd className="text-right font-semibold">{item.value} {item.unit}</dd>
              </div>
            ))}
          </dl>
        )}

        <div ref={buttons} className="flex flex-wrap gap-3">
          <QuantityStepper label="Quantity" value={quantity} onChange={setQuantity} min={minimum} max={Math.max(100, minimum)} disabled={!inStock} />
          <Button size="lg" className="min-w-40 flex-1" loading={busy === "cart"} disabled={cannotBuy} onClick={() => void add("panel")}>
            {busy === "cart" ? "Adding…" : "Add to cart"}
          </Button>
          {!preview && (
            <Button size="lg" variant="outline" className="min-w-40 flex-1" loading={busy === "buy"} disabled={cannotBuy} onClick={() => void add("buy")}>
              Buy now
            </Button>
          )}
        </div>
        {minimum > 1 && <p className="text-sm text-muted-foreground">The smallest order is {minimum} pieces.</p>}

        <div ref={messages} className="space-y-3 empty:hidden">
          {added && (
            <Alert tone="success">{added} <Link href="/cart">View cart</Link></Alert>
          )}
          {error && <Alert>{error}</Alert>}
          {wishlist.error && (
            <Alert>
              {wishlist.error.text} {wishlist.error.signIn && <Link href="/login">Sign in</Link>}
            </Alert>
          )}
        </div>

        <div className="-ml-3 flex flex-wrap gap-x-1">
          {selected && (
            <Button variant="ghost" size="sm" aria-pressed={isSaved} disabled={!hydrated} onClick={() => void wishlist.toggle(selected.id)}>
              <icons.wishlist size={20} fill={isSaved ? "currentColor" : "none"} className={isSaved ? "text-danger" : undefined} aria-hidden="true" />
              {isSaved ? "Saved to wishlist" : "Save to wishlist"}
            </Button>
          )}
          <Link href={`/compare?ids=${product.id}`} className={buttonVariants({ variant: "ghost", size: "sm" })}>
            <icons.compare size={20} aria-hidden="true" /> Compare
          </Link>
          {!preview && (
            <Link href="/b2b#enterprise-enquiry" className={buttonVariants({ variant: "ghost", size: "sm" })}>
              <icons.corporate size={20} aria-hidden="true" /> Bulk enquiry
            </Link>
          )}
        </div>

        {!preview && (
          <ul className="grid gap-4 rounded-lg border border-border bg-surface p-4 text-sm">
            <li className="flex gap-3">
              <icons.delivery size={20} className="shrink-0 text-primary" aria-hidden="true" />
              <div className="min-w-0 flex-1 space-y-2">
                <p className="font-semibold">Delivery</p>
                <p className="text-muted-foreground">
                  {!!product.lead_time_days && `Ready to send in ${product.lead_time_days} business ${product.lead_time_days === 1 ? "day" : "days"}. `}
                  Enter your PIN code for expected delivery and shipping cost.
                </p>
                <form onSubmit={(e) => void checkPin(e)} className="flex flex-wrap items-center gap-2">
                  <Input
                    aria-label="Delivery PIN code"
                    inputMode="numeric"
                    maxLength={6}
                    placeholder="6-digit PIN"
                    value={pinInput}
                    onChange={(e) => setPinInput(e.target.value.replace(/\D/g, "").slice(0, 6))}
                    className="h-9 w-36"
                  />
                  <Button type="submit" variant="outline" size="sm" loading={checkingPin}>
                    {checkingPin ? "Checking…" : "Check"}
                  </Button>
                </form>
                {pinError && <p className="text-xs text-danger">{pinError}</p>}
                {pinEstimate && (
                  pinEstimate.serviceable ? (
                    <p className="text-xs font-medium text-success">
                      Expected delivery to {pinEstimate.pin_code}
                      {pinEstimate.expected_delivery_date ? ` by ${formatDate(pinEstimate.expected_delivery_date)}` : ""}
                      {pinEstimate.estimated_days ? ` (${pinEstimate.estimated_days} days)` : ""}
                      {pinEstimate.shipping_inr ? ` · Shipping ${formatPrice(pinEstimate.shipping_inr)}` : ""}
                    </p>
                  ) : (
                    <p className="text-xs text-danger">{pinEstimate.reason}</p>
                  )
                )}
              </div>
            </li>
            {product.warranty_months !== undefined && (
              <li className="flex gap-3">
                <icons.warranty size={20} className="shrink-0 text-primary" aria-hidden="true" />
                <div>
                  <p className="font-semibold">Warranty</p>
                  <p className="text-muted-foreground">{warrantyText(product.warranty_months)}</p>
                </div>
              </li>
            )}
          </ul>
        )}
      </div>

      {!preview && selected && (
        <BuyBar target={buttons}>
          <p className="min-w-0 text-sm text-muted-foreground">
            <strong className="block font-display text-lg leading-tight text-foreground">{formatPrice(selected.price_inr)}</strong>{gstSuffix(selected.gst_rate)}
          </p>
          <Button size="lg" loading={busy === "cart"} disabled={cannotBuy} onClick={() => void add("bar")}>
            {!inStock ? "Out of stock" : busy === "cart" ? "Adding…" : "Add to cart"}
          </Button>
        </BuyBar>
      )}
    </div>
  );
}
