"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Alert } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Drawer } from "@/components/ui/dialog";
import { FreeDelivery } from "@/components/ui/free-delivery";
import { icons } from "@/components/ui/icons";
import { QuantityStepper } from "@/components/ui/quantity-stepper";
import { Loading, SkeletonRows } from "@/components/ui/skeleton";
import { useHydrated } from "@/hooks/useHydrated";
import { useOrderingPaused } from "@/hooks/useOrderingPaused";
import { formatPrice, priceWithGst, sumWithGst } from "@/lib/price";
import { cn } from "@/lib/utils";
import { ApiError } from "@/services/api";
import {
  cartDeliveryNote, getCart, MAX_QUANTITY, removeFromCart, setCartQuantity, type CartItem, type CartSummary,
} from "@/services/catalog";

const nameOf = (item: CartItem) => [item.product_name, item.title, item.personal_text].filter(Boolean).join(", ");

export function MiniCart({ count }: { count: number | undefined }) {
  const panel = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const [cart, setCart] = useState<CartSummary | null>(null);
  const [error, setError] = useState(false);
  const [problem, setProblem] = useState("");
  const [counting, setCounting] = useState(false);
  const change = useRef(0);
  const list = useRef<HTMLUListElement>(null);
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
    setProblem("");
    setOpen(true);
    panel.current?.showModal();
  }

  /** Shows the new number at once; after quick clicks only the answer to the last one counts. */
  async function update(line: CartItem, quantity: number) {
    const before = cart;
    const mine = ++change.current;
    setProblem("");
    setCounting(true);
    setCart((now) => now && {
      ...now,
      items: quantity ? now.items.map((item) => (item.line_id === line.line_id ? { ...item, quantity } : item))
        : now.items.filter((item) => item.line_id !== line.line_id),
    });
    if (!quantity) list.current?.focus(); // the button that had the focus is gone
    try {
      const updated = await (quantity ? setCartQuantity(line, quantity) : removeFromCart(line));
      if (mine === change.current) setCart(updated);
    } catch (failure) {
      if (mine !== change.current) return;
      setCart(before);
      setProblem(failure instanceof ApiError ? failure.message : "The cart could not be changed.");
    } finally {
      if (mine === change.current) setCounting(false);
    }
  }

  return (
    <>
      <button type="button" aria-label={count ? `Cart, ${count} ${count === 1 ? "item" : "items"}` : "Cart"} className="store-icon" disabled={!hydrated} onClick={showCart}>
        <icons.cart size={20} aria-hidden="true" />
        {!!count && <span className="store-count" aria-hidden="true">{count}</span>}
      </button>
      <Drawer ref={panel} title="Your cart" closeLabel="Close cart" onClose={() => setOpen(false)}>
        {problem && <Alert className="mb-4">{problem}</Alert>}
        {error ? <Alert>The cart could not be loaded.</Alert> : !cart ? (
          <Loading label="Loading cart…"><SkeletonRows /></Loading>
        ) : cart.items.length ? (
          <ul ref={list} tabIndex={-1} aria-label="Products" className="outline-none divide-y divide-border border-y border-border">
            {cart.items.map((item) => (
              <li key={item.line_id} className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-3 py-4">
                <div className="min-w-0">
                  <Link href={`/products/${encodeURIComponent(item.product_slug)}`} className="font-semibold hover:text-primary" onClick={close}>
                    {item.product_name}
                  </Link>
                  <p className="mt-1 break-words text-sm text-muted-foreground">{[item.title, item.personal_text && `“${item.personal_text}”`].filter(Boolean).join(", ")}</p>
                </div>
                <span className={cn("text-right font-display font-bold tabular-nums", counting && "opacity-50")}>{formatPrice(priceWithGst(item.line_total_inr, item.gst_rate))}</span>
                <QuantityStepper
                  label={`Quantity for ${nameOf(item)}`} value={item.quantity} max={MAX_QUANTITY}
                  onChange={(quantity) => void update(item, quantity)}
                />
                <Button variant="ghost" size="sm" className="-mr-3 self-center justify-self-end" onClick={() => void update(item, 0)}>Remove<span className="sr-only"> {nameOf(item)}</span></Button>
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
          <div className="space-y-3 py-4">
            <FreeDelivery cart={cart} />
            <p className="flex items-baseline justify-between gap-4">
              <span>Subtotal{cart.items.some((item) => Number(item.gst_rate) > 0) && " incl. GST"}</span>
              <strong className={cn("font-display text-xl tabular-nums", counting && "opacity-50")}>{formatPrice(sumWithGst(cart.items))}</strong>
            </p>
            <p className="text-sm text-muted-foreground">
              {cartDeliveryNote(cart)}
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
