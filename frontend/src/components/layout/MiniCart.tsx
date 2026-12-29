"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Alert } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";
import { Drawer } from "@/components/ui/dialog";
import { icons } from "@/components/ui/icons";
import { Loading, SkeletonRows } from "@/components/ui/skeleton";
import { useHydrated } from "@/hooks/useHydrated";
import { useOrderingPaused } from "@/hooks/useOrderingPaused";
import { formatPrice, hasGst } from "@/lib/price";
import { cartDeliveryNote, getCart, type CartSummary } from "@/services/catalog";

export function MiniCart({ count }: { count: number | undefined }) {
  const panel = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const [cart, setCart] = useState<CartSummary | null>(null);
  const [error, setError] = useState(false);
  const orderingPaused = useOrderingPaused();
  const hydrated = useHydrated(); // a click before this would be lost
  const close = () => panel.current?.close();

  useEffect(() => {
    if (!open) return;
    let active = true;
    getCart().then((summary) => { if (active) setCart(summary); }, () => { if (active) setError(true); });
    return () => { active = false; };
  }, [open]);

  function showCart() {
    setCart(null);
    setError(false);
    setOpen(true);
    panel.current?.showModal();
  }

  return (
    <>
      <button type="button" aria-label={count ? `Cart, ${count} ${count === 1 ? "item" : "items"}` : "Cart"} className="store-icon" disabled={!hydrated} onClick={showCart}>
        <icons.cart size={20} aria-hidden="true" />
        {!!count && <span className="store-count" aria-hidden="true">{count}</span>}
      </button>
      <Drawer ref={panel} title="Your cart" closeLabel="Close cart" onClose={() => setOpen(false)}>
        {error ? <Alert>The cart could not be loaded.</Alert> : !cart ? (
          <Loading label="Loading cart…"><SkeletonRows /></Loading>
        ) : cart.items.length ? (
          <ul className="divide-y divide-border border-y border-border">
            {cart.items.map((item) => (
              <li key={item.variant_id} className="grid grid-cols-[minmax(0,1fr)_auto] gap-4 py-4">
                <div className="min-w-0">
                  <Link href={`/products/${encodeURIComponent(item.product_slug)}`} className="font-semibold hover:text-primary" onClick={close}>
                    {item.product_name}
                  </Link>
                  <p className="mt-1 break-words text-sm text-muted-foreground">{item.title} · Qty {item.quantity}</p>
                </div>
                <span className="font-display font-bold tabular-nums">{formatPrice(item.line_total_inr)}</span>
              </li>
            ))}
          </ul>
        ) : (
          <div className="grid justify-items-center gap-3 py-8 text-center">
            <span className="grid size-12 place-items-center rounded-lg bg-muted text-primary"><icons.cart size={24} aria-hidden="true" /></span>
            <p className="text-muted-foreground">Your cart is empty.</p>
            <Link href="/shop" className={buttonVariants()} onClick={close}>Browse products</Link>
          </div>
        )}
        {!!cart?.items.length && (
          <div className="py-4">
            <p className="flex items-baseline justify-between gap-4">
              <span>Subtotal</span>
              <strong className="font-display text-xl tabular-nums">{formatPrice(cart.subtotal_inr)}</strong>
            </p>
            <p className="mt-1 text-sm text-muted-foreground">
              {cartDeliveryNote(cart, cart.items.some((item) => hasGst(item.gst_rate)))}
            </p>
          </div>
        )}
        <div className="mt-2 grid gap-3">
          {!!cart?.items.length && !orderingPaused && <Link href="/checkout" className={buttonVariants({ size: "lg" })} onClick={close}>Checkout</Link>}
          <Link href="/cart" className={buttonVariants({ variant: "outline", size: "lg" })} onClick={close}>View cart</Link>
        </div>
      </Drawer>
    </>
  );
}
