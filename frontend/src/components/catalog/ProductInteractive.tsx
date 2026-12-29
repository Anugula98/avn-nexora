"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";
import { SignInLink } from "@/components/account/SignInLink";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { QuantityStepper } from "@/components/ui/quantity-stepper";
import { useOrderingPaused } from "@/hooks/useOrderingPaused";
import { LowestPrice } from "@/components/ui/price";
import { discountFromMrp, formatPrice, hasGst, priceWithGst } from "@/lib/price";
import { keepClear } from "@/lib/keepClear";
import { packLine, featuresOf } from "@/lib/productDetails";
import { cn } from "@/lib/utils";
import type { Product } from "@/services/catalog";
import type { RatingSummary } from "@/services/reviews";
import { DeliveryCheck } from "./DeliveryCheck";
import { NotifyMe } from "./NotifyMe";
import { ProductChoice, useOptionalChoice, useProductChoice } from "./ProductChoice";
import { ProductPhotos } from "./ProductPhotos";
import { reviewCount, Stars } from "./Stars";
import { VariantPicker } from "./VariantPicker";

/**
 * Pictures, variant choice and buying. The product page puts a `ProductChoice` around it and the
 * sections below; elsewhere it brings its own. `preview` is the smaller version in the quick view.
 */
export function ProductInteractive({ product, preview = false, rating }: { product: Product; preview?: boolean; rating?: RatingSummary }) {
  const shared = useOptionalChoice();
  return shared ? <Buying rating={rating} /> : <ProductChoice product={product} preview={preview}><Buying rating={rating} /></ProductChoice>;
}

function Buying({ rating }: { rating?: RatingSummary }) {
  const choice = useProductChoice();
  const orderingPaused = useOrderingPaused();
  const { product, preview, selected, inStock, minimum, quantity, busy, cannotBuy, added, error, wishlist, hydrated } = choice;
  const isSaved = Boolean(selected) && wishlist.saved.includes(selected!.id);
  const Title = preview ? "h2" : "h1";
  const { highlights } = featuresOf(product);

  return (
    <section
      aria-label="Product"
      className={cn("grid", preview ? "items-start gap-7 md:grid-cols-2" : "gap-px bg-border wide:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]")}
    >
      <ProductPhotos />

      <div className={cn("flex min-w-0 flex-col gap-[1.375rem]", !preview && "bg-surface px-4 py-6 wide:px-8 wide:py-7")}>
        <div>
          {product.category_name && (
            <Link href={`/categories/${product.category_slug}`} className="inline-flex min-h-6 items-center text-[0.9375rem] font-semibold text-primary hover:underline">
              {product.category_name}
            </Link>
          )}
          <Title className={cn(
            "mb-2.5 mt-1.5 text-balance font-bold tracking-[-0.03em]",
            preview ? "text-2xl" : "text-[2.0625rem] wide:text-[2.625rem]", "leading-[1.08] wide:leading-[1.08]",
          )}>
            {product.name}
          </Title>
          {rating?.average != null && (
            <a href="#reviews" className="mb-2 inline-flex min-h-11 items-center gap-2 font-semibold text-primary hover:underline">
              <Stars value={rating.average} />
              {rating.average.toFixed(1)} ({reviewCount(rating.count)})
            </a>
          )}
          {product.short_description && <p className="text-lg leading-normal text-muted-foreground">{product.short_description}</p>}
          {!preview && highlights.length > 0 && (
            <>
              <h2 id="highlights-title" className="mb-2 mt-4 text-lg font-bold">Highlights</h2>
              <ul aria-labelledby="highlights-title" className="grid gap-x-5 gap-y-2 sm:grid-cols-2">
                {highlights.map((line) => (
                  <li key={line} className="flex gap-2.5 leading-snug">
                    <icons.check size={20} className="shrink-0 text-success" aria-hidden="true" />
                    <span className="min-w-0 [overflow-wrap:anywhere]">{line}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>

        {selected && <PriceLines />}
        <VariantPicker />

        {selected && (inStock ? (
          <>
            <PersonalText />
            <div ref={preview ? undefined : keepClear} className="flex flex-col gap-3">
              <div className="flex gap-3">
                <QuantityStepper
                  label="Quantity" value={quantity} onChange={choice.setQuantity} min={minimum} max={Math.max(100, minimum)}
                  className="h-14 shrink-0 rounded-button border-border bg-field"
                />
                <Button variant="cart" className="h-14 min-w-0 flex-1 px-2 text-[1.0625rem]" loading={busy === "cart"} disabled={cannotBuy} onClick={() => void choice.add("panel")}>
                  {busy === "cart" ? "Adding…" : "Add to cart"}
                </Button>
                <button
                  type="button" aria-pressed={isSaved} aria-label={isSaved ? "Remove from wishlist" : "Save to wishlist"} disabled={!hydrated}
                  onClick={() => void wishlist.toggle(selected.id)}
                  className="grid size-14 shrink-0 place-items-center rounded-button border border-border bg-field text-violet hover:bg-muted"
                >
                  <icons.wishlist size={24} fill={isSaved ? "currentColor" : "none"} aria-hidden="true" />
                </button>
              </div>
              {!preview && !orderingPaused && (
                <Button variant="buy" className="h-14 text-[1.0625rem]" loading={busy === "buy"} disabled={cannotBuy} onClick={() => void choice.add("buy")}>
                  Buy now
                </Button>
              )}
              {minimum > 1 && <p className="text-sm text-muted-foreground">The smallest order is {minimum} pieces.</p>}
            </div>
            <Messages />
            {preview ? <p aria-live="polite" className="font-semibold text-success">In stock</p> : <DeliveryCheck />}
          </>
        ) : (
          <>
            <NotifyMe key={selected.id} />
            {(added || error || wishlist.error) && <Messages />}
          </>
        ))}

        {preview && (
          <Link href={`/compare?ids=${product.id}`} className="flex min-h-11 items-center self-start text-[0.9375rem] font-semibold text-primary hover:underline">Compare</Link>
        )}
      </div>
    </section>
  );
}

/** The customer's own text for a personalised product, needed before it goes into the cart. */
function PersonalText() {
  const { product, personalText, setPersonalText, textMissing, hydrated } = useProductChoice();
  const box = useRef<HTMLInputElement>(null);
  // Every click on "Add to cart" without a text counts, so each one brings the customer here.
  useEffect(() => {
    if (textMissing) box.current?.focus();
  }, [textMissing]);
  if (!product.personal_text_label) return null;
  const longest = product.personal_text_max ?? 40;
  return (
    <Field
      label={product.personal_text_label}
      hint={`Up to ${longest} characters. We print it exactly as you write it, on every piece. For another text, add this one, then write the next one and add it too.`}
      error={textMissing ? "Write the text first." : undefined}
    >
      <Input
        ref={box} value={personalText} maxLength={longest} required autoComplete="off" disabled={!hydrated}
        onChange={(event) => setPersonalText(event.target.value)}
      />
    </Field>
  );
}

function PriceLines() {
  const { product, preview, selected } = useProductChoice();
  const { price_inr: price, gst_rate: rate, mrp_inr: mrp, prior_price_inr: prior } = selected!;
  const discount = discountFromMrp(price, rate, mrp);
  const pack = packLine(product, selected!);
  const delivery = product.delivery_from_inr;
  return (
    <div aria-live="polite">
      <p className="flex flex-wrap items-baseline gap-x-3.5 gap-y-1.5 text-muted-foreground">
        <strong className={cn("font-display font-bold tracking-tight text-foreground", preview ? "text-3xl" : "text-[2.5rem]", "leading-none")}>{formatPrice(price)}</strong>
        {hasGst(rate) && <span>+ GST</span>}
        {discount > 0 && mrp && (
          <>
            <span>MRP <s>{formatPrice(mrp)}</s></span>
            <span className="font-semibold text-success">You save {formatPrice(Number(mrp) - priceWithGst(price, rate))} ({discount}%)</span>
          </>
        )}
      </p>
      {hasGst(rate) && <p className="mt-2 text-[0.9375rem] text-muted-foreground">{formatPrice(priceWithGst(price, rate))} incl. GST</p>}
      {discount > 0 && <LowestPrice amount={price} prior={prior} gstRate={rate} className="mt-2 text-[0.9375rem]" />}
      {(pack || delivery) && (
        <p className="mt-2.5 text-[0.9375rem] text-muted-foreground">
          {[pack, delivery && `Delivery from ${formatPrice(delivery)}`].filter(Boolean).map((text) => `${text}.`).join(" ")}
        </p>
      )}
      {preview && <p className="mt-2 text-sm text-muted-foreground">SKU: <span className="font-semibold text-foreground">{selected!.sku}</span></p>}
    </div>
  );
}

function Messages() {
  const { messages, added, error, wishlist } = useProductChoice();
  return (
    <div ref={messages} className="space-y-3 empty:hidden">
      {added && <Alert tone="success">{added} <Link href="/cart">View cart</Link></Alert>}
      {error && <Alert>{error}</Alert>}
      {wishlist.error && <Alert>{wishlist.error.text} {wishlist.error.signIn && <SignInLink>Sign in</SignInLink>}</Alert>}
    </div>
  );
}
