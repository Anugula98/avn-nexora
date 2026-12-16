import { cn } from "@/lib/utils";
import { discountFromMrp, formatPrice, hasGst, priceWithGst } from "@/lib/price";
import { Badge } from "./badge";

/**
 * A catalogue price, which is before GST: the price, MRP, discount, and what it comes to with GST.
 * The rate is 0 while the seller is not registered for GST; then GST is not mentioned.
 */
export function Price({ amount, gstRate, mrp, from = false, showDiscount = true, size = "default", className }: {
  amount: number | string;
  gstRate: number | string;
  /** MRP includes all taxes. It is shown only when it is above the price with GST. */
  mrp?: number | string | null;
  /** For several prices: "From ₹1,299". */
  from?: boolean;
  /** Switch off where the discount is already shown, for example on the picture. */
  showDiscount?: boolean;
  size?: "default" | "large";
  className?: string;
}) {
  const discount = discountFromMrp(amount, gstRate, mrp);
  return (
    <div className={className}>
      <p className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-sm text-muted-foreground">
        {from && <span>From </span>}
        <strong className={cn("font-display font-bold text-foreground", size === "large" ? "text-3xl" : "text-xl")}>
          {formatPrice(amount)}
        </strong>{" "}
        {hasGst(gstRate) && <span>+ GST</span>}{" "}
        {discount > 0 && mrp && (
          <>
            <span>MRP <s>{formatPrice(mrp)}</s></span>{" "}
            {showDiscount && <Badge tone="success">{discount}% off</Badge>}
          </>
        )}
      </p>{" "}
      {hasGst(gstRate) && (
        <p className="mt-1 text-sm text-muted-foreground">{formatPrice(priceWithGst(amount, gstRate))} incl. GST</p>
      )}
    </div>
  );
}
