import { cn } from "@/lib/utils";
import { discountFromMrp, formatPrice, gstSuffix, hasGst, priceWithGst } from "@/lib/price";

/**
 * Goes with every price reduction (E-Commerce Rules 2020, rule 4(13), from 1 January 2027).
 * Without an earlier price the product never cost anything else, so its lowest price is this one.
 */
export function LowestPrice({ amount, prior, gstRate, className }: {
  amount: number | string;
  /** The lowest price in the 30 days before the present one began. */
  prior?: number | string | null;
  gstRate: number | string;
  className?: string;
}) {
  return (
    <p className={cn("text-sm text-muted-foreground", className)}>
      {prior ? "Lowest price in the 30 days before" : "Lowest price in the last 30 days"}:{" "}
      {formatPrice(prior || amount)}{gstSuffix(gstRate)}
    </p>
  );
}

/**
 * A catalogue price, which is before GST: the price, MRP, discount, and what it comes to with GST.
 * The rate is 0 while the seller is not registered for GST; then GST is not mentioned.
 */
export function Price({ amount, gstRate, mrp, prior, from = false, showDiscount = true, size = "default", className }: {
  amount: number | string;
  gstRate: number | string;
  /** MRP includes all taxes. It is shown only when it is above the price with GST. */
  mrp?: number | string | null;
  /** The lowest price in the 30 days before this one; shown together with a discount. */
  prior?: number | string | null;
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
            {showDiscount && <span className="font-semibold text-success">{discount}% off</span>}
          </>
        )}
      </p>{" "}
      {hasGst(gstRate) && (
        <p className="mt-1 text-sm text-muted-foreground">{formatPrice(priceWithGst(amount, gstRate))} incl. GST</p>
      )}
      {discount > 0 && <LowestPrice amount={amount} prior={prior} gstRate={gstRate} className="mt-1" />}
    </div>
  );
}
