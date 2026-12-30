"use client";

import { Button, buttonVariants } from "@/components/ui/button";
import { formatPrice, gstSuffix, priceWithGst } from "@/lib/price";
import { packOf } from "@/lib/productDetails";
import { cn } from "@/lib/utils";
import { useProductChoice } from "./ProductChoice";

/**
 * Price, colour and "Add to cart" at the bottom of a phone's product page. It must be the last
 * thing on the page: it stops there, so it never covers the footer.
 */
export function BuyBar() {
  const { selected, name, inStock, busy, cannotBuy, add } = useProductChoice();
  if (!selected) return null;
  const pack = packOf(selected);
  return (
    <div role="region" aria-label="Buy this product" className="buy-bar sticky bottom-0 z-30 -mx-[var(--store-gutter)] flex items-center gap-4 border-t border-border bg-background px-4 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-3 wide:hidden">
      <p className="min-w-0 max-w-[50%] text-[0.8125rem] leading-tight text-muted-foreground">
        <strong className="block font-display text-[1.3125rem] text-foreground">{formatPrice(priceWithGst(selected.price_inr, selected.gst_rate))}</strong>
        {name === selected.title ? name : [name, pack].filter(Boolean).join(", ")}{gstSuffix(selected.gst_rate)}
      </p>
      {inStock ? (
        <Button variant="cart" className="h-[3.125rem] flex-1 text-base" loading={busy === "cart"} disabled={cannotBuy} onClick={() => void add("bar")}>
          {busy === "cart" ? "Adding…" : "Add to cart"}
        </Button>
      ) : <a href="#notify" className={cn(buttonVariants({ variant: "cart" }), "h-[3.125rem] flex-1 text-base")}>Notify me</a>}
    </div>
  );
}
