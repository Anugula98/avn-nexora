"use client";

import { useState, type FormEvent } from "react";
import { usePolling } from "@/hooks/usePolling";
import { apiRequest } from "@/services/api";

interface TrackingResult {
  order_number: string;
  order_status: string;
  shipment: null | {
    awb_number: string;
    courier: string;
    status: string;
    events: { courier_status: string; location: string; description: string; occurred_at: string }[];
  };
}

/** What the visitor typed, kept in memory so the status can be refreshed. */
interface Lookup { number: string; email: string; token: string }

const FINISHED = ["delivered", "cancelled", "refunded", "returned"];

// POST keeps the email and tracking code out of URLs and server logs.
function fetchTracking({ number, email, token }: Lookup, signal?: AbortSignal) {
  return apiRequest<TrackingResult>(`/orders/${encodeURIComponent(number)}/tracking/`, {
    method: "POST", body: JSON.stringify({ email, token }), cache: "no-store", signal,
  });
}

const field = "min-h-10 w-full rounded-md border border-border bg-background px-3 py-2 text-sm";

export function TrackingForm({ initialOrder }: { initialOrder: string }) {
  const [result, setResult] = useState<TrackingResult | null>(null);
  const [lookup, setLookup] = useState<Lookup | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  usePolling(async (signal) => {
    if (!lookup) return;
    const latest = await fetchTracking(lookup, signal);
    // Ignore an answer for an order the visitor has since replaced.
    if (!signal.aborted) setResult((shown) => (shown?.order_number === latest.order_number ? latest : shown));
  }, result !== null && !FINISHED.includes(result.order_status));

  async function track(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const next: Lookup = {
      number: String(form.get("order")).trim(),
      email: String(form.get("email")).trim(),
      token: String(form.get("token")).trim(),
    };
    setBusy(true);
    setResult(null);
    setError("");
    try {
      setResult(await fetchTracking(next));
      setLookup(next);
    } catch (error) {
      setError(error instanceof Error ? error.message : "Tracking is temporarily unavailable.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <form onSubmit={track} className="grid gap-4 rounded-md border border-border bg-surface p-5">
        <label className="grid gap-1 text-sm font-semibold">Order number
          <input name="order" required defaultValue={initialOrder} maxLength={50} className={field} />
        </label>
        <label className="grid gap-1 text-sm font-semibold">Email for guest orders
          <input name="email" type="email" autoComplete="email" className={field} />
        </label>
        <label className="grid gap-1 text-sm font-semibold">Guest tracking code
          <input name="token" type="password" autoComplete="off" className={field} />
        </label>
        <button type="submit" className="store-button justify-self-start" disabled={busy}>{busy ? "Looking up order…" : "Track order"}</button>
      </form>
      {error && <p role="alert" className="rounded-md border border-border bg-surface p-4">{error}</p>}
      {result && (
        <section className="space-y-3 rounded-md border border-border bg-surface p-5" aria-live="polite">
          <h2 className="text-2xl font-bold">{result.order_number}</h2>
          <p className="capitalize">{result.order_status.replaceAll("_", " ")}</p>
          {result.shipment ? (
            <>
              <p>{result.shipment.courier} · {result.shipment.awb_number}</p>
              <p className="capitalize">{result.shipment.status.replaceAll("_", " ")}</p>
              <ul className="divide-y divide-border">
                {result.shipment.events.map((event, index) => (
                  <li key={index} className="py-3 text-sm">
                    <p className="font-semibold">{event.courier_status}</p>
                    <p>{event.description || event.location}</p>
                    <time dateTime={event.occurred_at} className="text-muted-foreground">{new Date(event.occurred_at).toLocaleString("en-IN")}</time>
                  </li>
                ))}
              </ul>
            </>
          ) : <p className="text-muted-foreground">Tracking updates will appear once the order ships.</p>}
        </section>
      )}
    </div>
  );
}
