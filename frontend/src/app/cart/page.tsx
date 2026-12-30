"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Picture } from "@/components/account/Picture";
import { SpoolPicture } from "@/components/catalog/SpoolPicture";
import { Alert } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { FreeDelivery } from "@/components/ui/free-delivery";
import { icons, productTypeIcons } from "@/components/ui/icons";
import { QuantityStepper } from "@/components/ui/quantity-stepper";
import { Loading, SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { useOrderingPaused } from "@/hooks/useOrderingPaused";
import { formatPrice, hasGst } from "@/lib/price";
import { cn } from "@/lib/utils";
import { ApiError } from "@/services/api";
import { cartDeliveryNote, getCart, MAX_QUANTITY, removeFromCart, saveCartItemForLater, setCartQuantity, type CartItem, type CartSummary } from "@/services/catalog";

/** Tells the lines apart for a screen reader, also when one product is there with several texts. */
const nameOf = (item: CartItem) => [item.product_name, item.title, item.personal_text].filter(Boolean).join(", ");

export default function CartPage() {
  const [cart, setCart] = useState<CartSummary | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [error, setError] = useState<{ text: string; signIn?: boolean } | null>(null);
  const [notice, setNotice] = useState<{ text: string; wishlist?: boolean } | null>(null);
  const [moving, setMoving] = useState<number | null>(null);
  const [counting, setCounting] = useState(false);
  const orderingPaused = useOrderingPaused();
  const heading = useRef<HTMLHeadingElement>(null);
  const change = useRef(0);

  const load = useCallback(() => {
    getCart().then(
      (summary) => { setCart(summary); setLoadError(null); },
      (err) => setLoadError(err instanceof ApiError ? err.message : "Could not load cart.")
    );
  }, []);
  useEffect(load, [load]);

  async function handleQty(line: CartItem, quantity: number) {
    const before = cart;
    const mine = ++change.current; // after quick clicks only the answer to the last one counts
    setError(null);
    setNotice(null);
    setCounting(true);
    setCart((now) => now && {
      ...now, items: now.items.map((item) => (item.line_id === line.line_id ? { ...item, quantity } : item)),
    });
    try {
      const updated = await setCartQuantity(line, quantity);
      if (mine === change.current) setCart(updated);
    } catch (err) {
      if (mine !== change.current) return;
      setCart(before);
      setError({ text: err instanceof ApiError ? err.message : "Could not update quantity." });
    } finally {
      if (mine === change.current) setCounting(false);
    }
  }

  /** Takes a product out of the cart: removed, or moved to the wishlist. */
  async function takeOut(line: CartItem, act: () => Promise<CartSummary>, done: typeof notice, failed: (err: unknown) => typeof error) {
    setError(null);
    setNotice(null);
    setMoving(line.line_id);
    try {
      setCart(await act());
      setNotice(done);
      heading.current?.focus(); // the button that had the focus is gone
    } catch (err) {
      setError(failed(err));
    } finally {
      setMoving(null);
    }
  }

  const count = cart?.items.reduce((total, item) => total + item.quantity, 0) ?? 0;
  return (
    <div className="space-y-6 py-4">
      <div>
        <h1 ref={heading} tabIndex={-1} className="text-3xl font-bold tracking-tight outline-none md:text-4xl">Shopping Cart</h1>
        {count > 0 && <p className="mt-2 text-muted-foreground">{count} {count === 1 ? "item" : "items"}</p>}
      </div>
      {error && (
        <Alert>
          {error.text} {error.signIn && <Link href="/login?next=/cart">Sign in</Link>}
        </Alert>
      )}
      {notice && (
        <Alert tone="success">
          {notice.text} {notice.wishlist && <Link href="/wishlist">View wishlist</Link>}
        </Alert>
      )}
      {cart?.warnings.map((warning, index) => <Alert key={index} tone="warning">{warning}</Alert>)}

      {!cart ? (
        loadError ? <ErrorState title="Your cart could not be loaded" text={loadError} onRetry={load} />
          : <Loading label="Loading cart…"><SkeletonRows /></Loading>
      ) : cart.items.length === 0 ? (
        <EmptyState icon={icons.cart} title="Your cart is empty." text="Products that you add to your cart appear here.">
          <Link href="/shop" className={buttonVariants()}>Browse products</Link>
          <Link href="/wishlist" className={buttonVariants({ variant: "outline" })}>View wishlist</Link>
        </EmptyState>
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <ul aria-label="Products in your cart" className="divide-y divide-border rounded-lg border border-border bg-surface px-4 sm:px-6">
            {cart.items.map((item) => (
              <li key={item.line_id} className="grid gap-4 py-5 sm:grid-cols-[minmax(0,1fr)_auto]">
                <div className="flex min-w-0 gap-4">
                  {!item.image_url && item.product_type === "filament" && item.colour_hex ? (
                    <span className="grid size-20 shrink-0 place-items-center overflow-hidden rounded-md bg-muted"><SpoolPicture colour={item.colour_hex} /></span>
                  ) : <Picture src={item.image_url} icon={productTypeIcons[item.product_type ?? ""] ?? icons.orders} />}
                  <div className="min-w-0">
                  <Link href={`/products/${encodeURIComponent(item.product_slug)}`} className="font-display text-lg font-bold leading-snug hover:text-primary">
                    {item.product_name}
                  </Link>
                  <p className="mt-1 break-words text-sm text-muted-foreground">{item.title} · SKU {item.sku}</p>
                  {item.personal_text && <p className="mt-1 break-words text-sm">Your text: <strong>{item.personal_text}</strong></p>}
                  <p className="mt-1 text-sm text-muted-foreground">
                    {formatPrice(item.unit_price_inr)} each{hasGst(item.gst_rate) && ` + ${Number(item.gst_rate)}% GST`}
                  </p>
                  </div>
                </div>
                <div className="flex items-center justify-between gap-4 sm:justify-end">
                  <QuantityStepper
                    label={`Quantity for ${nameOf(item)}`} value={item.quantity} max={MAX_QUANTITY}
                    disabled={moving !== null} onChange={(quantity) => void handleQty(item, quantity)}
                  />
                  <p className={cn("min-w-24 text-right font-display text-lg font-bold tabular-nums", counting && "opacity-50")}>
                    {formatPrice(item.line_total_inr)}
                  </p>
                </div>
                <div className="-ml-3 flex flex-wrap sm:col-span-2">
                  <Button
                    variant="ghost" size="sm" disabled={moving !== null}
                    onClick={() => void takeOut(
                      item, () => saveCartItemForLater(item),
                      { text: "Item moved to your wishlist.", wishlist: true },
                      (err) => err instanceof ApiError && [401, 403].includes(err.status)
                        ? { text: "Sign in to save an item for later.", signIn: true } : { text: "Could not save the item for later." }
                    )}
                  >
                    <icons.wishlist size={16} aria-hidden="true" />
                    Save for later<span className="sr-only">: {nameOf(item)}</span>
                  </Button>
                  <Button
                    variant="ghost" size="sm" disabled={moving !== null}
                    onClick={() => void takeOut(
                      item, () => removeFromCart(item),
                      { text: `${item.product_name}${item.personal_text ? ` “${item.personal_text}”` : ""} removed from your cart.` },
                      (err) => ({ text: err instanceof ApiError ? err.message : "Could not remove item." })
                    )}
                  >
                    <icons.remove size={16} aria-hidden="true" />
                    Remove<span className="sr-only">: {nameOf(item)}</span>
                  </Button>
                </div>
              </li>
            ))}
          </ul>

          <Card className="space-y-4 lg:sticky lg:top-4">
            <h2 className="text-xl font-bold">Summary</h2>
            <p className="flex items-baseline justify-between gap-4">
              <span>Subtotal</span>
              <strong className={cn("font-display text-2xl tabular-nums", counting && "opacity-50")}>{formatPrice(cart.subtotal_inr)}</strong>
            </p>
            <FreeDelivery cart={cart} />
            <p className="text-sm text-muted-foreground">
              {cartDeliveryNote(cart, cart.items.some((item) => hasGst(item.gst_rate)))}
            </p>
            {orderingPaused
              ? <Alert tone="info">Ordering is paused for now. Your cart stays here.</Alert>
              : <Link href="/checkout" className={buttonVariants({ size: "lg", className: "w-full" })}>Proceed to Checkout</Link>}
            <Link href="/shop" className={buttonVariants({ variant: "outline", className: "w-full" })}>Continue shopping</Link>
          </Card>
        </div>
      )}
    </div>
  );
}
