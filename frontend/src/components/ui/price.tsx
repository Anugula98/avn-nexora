import { cn } from "@/lib/utils";
import { formatPrice, hasGst, priceWithGst, reduction } from "@/lib/price";

/**
 * Goes with every price reduction (E-Commerce Rules 2020, rule 4(13), from 1 January 2027).
 * All prices here are before GST, as the catalogue has them, and shown with it.
 */
export function LowestPrice({ prior, gstRate, className }: {
  /** The lowest price in the 30 days before the present one began. */
  prior: number | string;
  gstRate: number | string;
  className?: string;
}) {
  return (
    <p className={cn("text-sm text-muted-foreground", className)}>
      Lowest price in the 30 days before: {formatPrice(priceWithGst(prior, gstRate))}
    </p>
  );
}

/** For companies, which get the GST back. Nothing while the seller is not registered. */
export function BeforeGst({ amount, gstRate, className }: { amount: number | string; gstRate: number | string; className?: string }) {
  if (!hasGst(gstRate)) return null;
  return <p className={cn("text-sm text-muted-foreground", className)}>{formatPrice(amount)} + {Number(gstRate)}% GST</p>;
}

/**
 * A catalogue price: what the customer pays with GST, then the MRP, a reduction, and the price
 * before GST. The rate is 0 while the seller is not registered; then GST is not mentioned.
 */
export function Price({ amount, gstRate, mrp, prior, from = false, showDiscount = true, size = "default", className }: {
  /** Before GST. */
  amount: number | string;
  gstRate: number | string;
  /** MRP includes all taxes. It is shown only when it is above the price with GST. */
  mrp?: number | string | null;
  /** The lowest price in the 30 days before this one, before GST. */
  prior?: number | string | null;
  /** For several prices: "From ₹1,299". */
  from?: boolean;
  /** Switch off where the discount is already shown, for example on the picture. */
  showDiscount?: boolean;
  size?: "default" | "large";
  className?: string;
}) {
  const full = priceWithGst(amount, gstRate);
  const discount = reduction(amount, prior);
  return (
    <div className={className}>
      <p className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-sm text-muted-foreground">
        {from && <span>From </span>}
        <strong className={cn("font-display font-bold text-foreground", size === "large" ? "text-3xl" : "text-xl")}>
          {formatPrice(full)}
        </strong>{" "}
        {hasGst(gstRate) && <span>incl. GST</span>}{" "}
        {discount > 0 && showDiscount && <span className="font-semibold text-success">{discount}% off</span>}
      </p>{" "}
      {Number(mrp) > full && <p className="mt-1 text-sm text-muted-foreground">MRP {formatPrice(mrp!)} (incl. of all taxes)</p>}{" "}
      <BeforeGst amount={amount} gstRate={gstRate} className="mt-1" />
      {discount > 0 && prior && <LowestPrice prior={prior} gstRate={gstRate} className="mt-1" />}
    </div>
  );
}
