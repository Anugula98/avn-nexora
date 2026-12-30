"use client";

import { useState, type FormEvent } from "react";
import { icons } from "@/components/ui/icons";
import { formatDate } from "@/lib/date";
import { formatPrice, gstSuffix, priceWithGst } from "@/lib/price";
import { cn } from "@/lib/utils";
import { ApiError, apiRequest, withQuery } from "@/services/api";
import type { DeliveryEstimate } from "@/services/responses";
import { useProductChoice } from "./ProductChoice";

type Answer = { tone: "good" | "bad"; text: string; load: string };

function describe(estimate: DeliveryEstimate, gstRate: string): string {
  const { expected_delivery_date: date, estimated_days: days, shipping_inr: cost } = estimate;
  const time = days ? `${days} ${days === 1 ? "day" : "days"}` : "";
  const arrival = date ? `Arrives by ${formatDate(date)}${time && ` (${time})`}.`
    : time ? `Arrives in about ${time}.` : `We deliver to ${estimate.pin_code}.`;
  return `${arrival}${cost ? ` Shipping ${formatPrice(priceWithGst(cost, gstRate))}${gstSuffix(gstRate)}.` : ""}`;
}

/** Stock, the time to send it, and the delivery date for a PIN code. */
export function DeliveryCheck() {
  const { product, selected, quantity, hydrated } = useProductChoice();
  const [pin, setPin] = useState("");
  const [checking, setChecking] = useState(false);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const days = product.lead_time_days;
  // The shipping cost follows the weight, so an answer for another quantity or size is not shown.
  const weight = selected?.weight_grams || product.weight_grams;
  const load = `${quantity} x ${weight}`;
  const current = answer?.load === load ? answer : null;

  async function check(event: FormEvent) {
    event.preventDefault();
    if (checking) return;
    if (!/^\d{6}$/.test(pin)) {
      setAnswer({ tone: "bad", text: "Enter all 6 digits of your PIN code.", load });
      return;
    }
    setChecking(true);
    try {
      const estimate = await apiRequest<DeliveryEstimate>(withQuery("/shipping/estimate/", {
        pin_code: pin,
        lead_time_days: product.lead_time_days || 0,
        weight_grams: weight ? weight * quantity : undefined,
      }));
      setAnswer(estimate.serviceable
        ? { tone: "good", text: describe(estimate, selected?.gst_rate ?? "0"), load }
        : { tone: "bad", text: estimate.reason || `We cannot deliver to ${pin}.`, load });
    } catch (failure) {
      setAnswer({
        tone: "bad", load,
        text: failure instanceof ApiError ? failure.message : "Could not check delivery for this PIN code.",
      });
    } finally {
      setChecking(false);
    }
  }

  return (
    <div className="rounded-lg border border-border bg-surface px-[1.375rem] py-[1.125rem]">
      <p aria-live="polite" className="mb-3 font-semibold text-success">
        {product.made_to_order ? "Printed after you order." : "In stock."}
        {!!days && ` Ready to send in ${days} business ${days === 1 ? "day" : "days"}.`}
        {selected?.low_stock_count != null && <span className="block text-warning">Only {selected.low_stock_count} left in stock</span>}
      </p>
      <form noValidate onSubmit={(event) => void check(event)} className="flex flex-wrap items-center gap-x-3 gap-y-2.5">
        <label htmlFor="delivery-pin" className="basis-full font-semibold wide:flex-1 wide:basis-[7.5rem]">Deliver to PIN code</label>
        <input
          id="delivery-pin" inputMode="numeric" maxLength={6} autoComplete="postal-code" value={pin}
          aria-describedby="delivery-answer" aria-invalid={current?.tone === "bad" || undefined}
          onChange={(event) => { setPin(event.target.value.replace(/\D/g, "").slice(0, 6)); setAnswer(null); }}
          className="h-[2.875rem] w-28 rounded-md border border-border bg-field px-3.5 font-semibold"
        />
        <button
          type="submit" disabled={!hydrated} aria-busy={checking || undefined} aria-disabled={checking || undefined}
          className="inline-flex h-[2.875rem] items-center gap-2 rounded-md border border-primary px-[1.125rem] font-semibold text-primary hover:bg-muted disabled:opacity-60 aria-busy:opacity-60"
        >
          {checking && <icons.loading size={16} className="animate-spin" aria-hidden="true" />}
          {checking ? "Checking…" : "Check"}
        </button>
      </form>
      <p
        id="delivery-answer" role="status"
        className={cn("mt-3 text-[0.9375rem]", !current || checking ? "text-muted-foreground" : current.tone === "bad" && "text-warning")}
      >
        {checking ? "Checking delivery…" : current?.text ?? "Check for the delivery date and shipping cost."}
      </p>
    </div>
  );
}
