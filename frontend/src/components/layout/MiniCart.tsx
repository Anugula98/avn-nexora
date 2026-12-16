"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ShoppingCart, X } from "lucide-react";
import { hasGst } from "@/lib/price";
import { getCart, type CartSummary } from "@/services/catalog";

export function MiniCart({ count }: { count: number | undefined }) {
  const panel = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const [cart, setCart] = useState<CartSummary | null>(null);
  const [error, setError] = useState(false);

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
      <button type="button" aria-label={count ? `Cart, ${count} items` : "Cart"} className="store-icon" onClick={showCart}>
        <ShoppingCart size={19} aria-hidden="true" />
        {!!count && <span className="store-count" aria-hidden="true">{count}</span>}
      </button>
      <dialog ref={panel} aria-labelledby="mini-cart-title" className="store-drawer" onClose={() => setOpen(false)}>
        <div className="flex items-center justify-between border-b border-border pb-3">
          <h2 id="mini-cart-title" className="text-2xl font-bold">Your cart</h2>
          <form method="dialog"><button aria-label="Close cart" className="store-icon"><X size={20} aria-hidden="true" /></button></form>
        </div>
        {error ? <p role="alert" className="py-5">The cart could not be loaded.</p> : (
          !cart ? <p role="status" className="py-5">Loading cart…</p> : (
            cart.items.length ? (
              <ul className="divide-y divide-border">
                {cart.items.map((item) => (
                  <li key={item.variant_id} className="grid grid-cols-[1fr_auto] gap-3 py-4 text-sm">
                    <div>
                      <Link href={`/products/${encodeURIComponent(item.product_slug)}`} className="font-semibold hover:underline" onClick={() => panel.current?.close()}>
                        {item.product_name}
                      </Link>
                      <p className="mt-1 text-muted-foreground">{item.title} · Qty {item.quantity}</p>
                    </div>
                    <span className="font-semibold">₹{item.line_total_inr}</span>
                  </li>
                ))}
              </ul>
            ) : <p className="py-5 text-muted-foreground">Your cart is empty.</p>
          )
        )}
        {cart && !!cart.items.length && (
          <div className="border-t border-border py-4">
            <p className="flex justify-between font-semibold"><span>Subtotal</span><span>₹{cart.subtotal_inr}</span></p>
            <p className="mt-1 text-xs text-muted-foreground">{cart.items.some((item) => hasGst(item.gst_rate)) ? "GST and shipping are" : "Shipping is"} added at checkout.</p>
          </div>
        )}
        <div className="mt-2 flex flex-wrap gap-2">
          <Link href="/cart" className="store-button" onClick={() => panel.current?.close()}>View cart</Link>
          {!!cart?.items.length && <Link href="/checkout" className="store-button store-button-secondary" onClick={() => panel.current?.close()}>Checkout</Link>}
        </div>
      </dialog>
    </>
  );
}
