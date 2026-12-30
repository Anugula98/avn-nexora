import { icons } from "@/components/ui/icons";
import { formatPrice } from "@/lib/price";
import { missingForFreeDelivery, type CartSummary } from "@/services/catalog";

/** How much is missing for free delivery. Shows nothing while the shop has no free delivery. */
export function FreeDelivery({ cart }: { cart: CartSummary }) {
  const missing = missingForFreeDelivery(cart);
  if (missing === null) return null;
  const from = Number(cart.free_delivery_from_inr);
  return (
    <div role="status" className="rounded-lg border border-border bg-muted p-3 text-sm">
      <p className="flex items-start gap-2 font-semibold">
        <icons.delivery size={20} className="shrink-0 text-success" aria-hidden="true" />
        {missing === 0 ? "Your order has free delivery." : `Add ${formatPrice(missing)} more for free delivery.`}
      </p>
      <div aria-hidden="true" className="mt-2 h-1.5 overflow-hidden rounded-full bg-border">
        <div className="h-full rounded-full bg-success" style={{ width: `${Math.round(100 * (from - missing) / from)}%` }} />
      </div>
    </div>
  );
}
