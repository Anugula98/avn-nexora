/**
 * Catalogue prices are stored before GST. Customers always see the price with GST first: that is
 * the total price of the E-Commerce Rules 2020, and MRP includes all taxes too.
 */
export function priceWithGst(price: number | string, gstRate: number | string | undefined): number {
  const paise = Math.round(Number(price) * 100);
  return Math.round((paise * (100 + (Number(gstRate) || 0))) / 100) / 100;
}

/** The API sends the rate 0 while the seller is not registered for GST; then nothing mentions it. */
export function hasGst(gstRate: number | string | undefined): boolean {
  return Number(gstRate) > 0;
}

/** Goes behind a price with GST. */
export function gstSuffix(gstRate: number | string | undefined): string {
  return hasGst(gstRate) ? " incl. GST" : "";
}

/**
 * How much lower the price is than before, in percent. Measured from the lowest price of the 30
 * days before it (rule 4(13), from 1 January 2027), never from MRP: nobody may have paid that.
 */
export function reduction(price: number | string, prior: number | string | null | undefined): number {
  const now = Number(price);
  const before = Number(prior);
  return prior && Number.isFinite(now) && before > now ? Math.round(((before - now) / before) * 100) : 0;
}

/** Several cart lines with GST, each rounded to the paisa. */
export function sumWithGst(items: { line_total_inr: string; gst_rate: string }[]): number {
  return items.reduce((sum, item) => sum + Math.round(priceWithGst(item.line_total_inr, item.gst_rate) * 100), 0) / 100;
}

export function formatInr(amount: number): string {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(amount);
}

/** For display: ₹1,299, and ₹1,299.50 when there are paise. */
export function formatPrice(amount: number | string): string {
  return formatInr(Number(amount)).replace(/\.00$/, "");
}
