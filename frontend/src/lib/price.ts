/**
 * Catalogue prices are before GST; checkout adds it. MRP includes all taxes, so a discount is
 * measured from MRP to the price with GST.
 */
export function priceWithGst(price: number | string, gstRate: number | string): number {
  const paise = Math.round(Number(price) * 100);
  return Math.round((paise * (100 + Number(gstRate))) / 100) / 100;
}

/** The API sends the rate 0 while the seller is not registered for GST; then nothing mentions it. */
export function hasGst(gstRate: number | string | undefined): boolean {
  return Number(gstRate) > 0;
}

export function gstSuffix(gstRate: number | string | undefined): string {
  return hasGst(gstRate) ? " + GST" : "";
}

export function discountFromMrp(
  price: number | string,
  gstRate: number | string,
  mrp: number | string | null | undefined
): number {
  const full = priceWithGst(price, gstRate);
  const top = Number(mrp);
  return mrp && Number.isFinite(full) && top > full ? Math.round(((top - full) / top) * 100) : 0;
}

export function formatInr(amount: number): string {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(amount);
}

/** For display: ₹1,299, and ₹1,299.50 when there are paise. */
export function formatPrice(amount: number | string): string {
  return formatInr(Number(amount)).replace(/\.00$/, "");
}
