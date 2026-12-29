"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { StatusBadge, statusLabel } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { courierUpdate } from "@/lib/courierUpdate";
import { formatDate, formatDateTime } from "@/lib/date";
import { usePolling } from "@/hooks/usePolling";
import { useSignedIn } from "@/hooks/useSignedIn";
import { apiRequest } from "@/services/api";
import type { TrackingResult } from "@/services/responses";

/** What the visitor typed, kept in memory so the status can be refreshed. */
interface Lookup { number: string; email: string; token: string }

const FINISHED = ["delivered", "cancelled", "refunded", "returned"];

// POST keeps the email and tracking code out of URLs and server logs.
function fetchTracking({ number, email, token }: Lookup, signal?: AbortSignal) {
  return apiRequest<TrackingResult>(`/orders/${encodeURIComponent(number)}/tracking/`, {
    method: "POST", body: JSON.stringify({ email, token }), cache: "no-store", signal,
  });
}

export function TrackingForm({ initialOrder }: { initialOrder: string }) {
  const [result, setResult] = useState<TrackingResult | null>(null);
  const [lookup, setLookup] = useState<Lookup | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  // Signed in: the order number is enough. Guests also give the email and the code from checkout.
  const signedIn = useSignedIn();
  // The button waits for that answer. Pressed before the page is ready, the browser would put the
  // email and the code in the address; pressed while the guest fields go away, it moves off the click.
  // With no answer in 3 seconds the guest fields stay for good, so the button still never moves.
  const [gaveUp, setGaveUp] = useState(false);
  useEffect(() => {
    if (signedIn !== undefined) return;
    const timer = window.setTimeout(() => setGaveUp(true), 3000);
    return () => window.clearTimeout(timer);
  }, [signedIn]);
  const ready = gaveUp || signedIn !== undefined;

  useEffect(() => {
    const trimmed = initialOrder.trim();
    if (!trimmed) return;
    const controller = new AbortController();
    // The link in a guest's order email carries the tracking code after "#", which browsers never
    // send to a server. Read it once, then take it out of the address bar.
    const code = new URLSearchParams(window.location.hash.slice(1)).get("code") ?? "";
    if (code) window.history.replaceState(null, "", window.location.pathname + window.location.search);
    const initial: Lookup = { number: trimmed, email: "", token: code };
    fetchTracking(initial, controller.signal)
      .then((res) => {
        if (controller.signal.aborted) return;
        setResult(res);
        setLookup(initial);
        setError("");
      })
      .catch(() => {
        // Guest orders need email and tracking code; leave the form ready without an error.
      });
    return () => controller.abort();
  }, [initialOrder]);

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
      email: String(form.get("email") ?? "").trim(),
      token: String(form.get("token") ?? "").trim(),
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

  const shipment = result?.shipment;
  return (
    <div className="space-y-6">
      <Card>
        <form onSubmit={track} className="grid gap-4 sm:grid-cols-2">
          <Field label="Order number" className="sm:col-span-2">
            <Input name="order" required defaultValue={initialOrder} maxLength={50} />
          </Field>
          {(gaveUp || signedIn !== true) && (
            <>
              <Field label="Email for guest orders"><Input name="email" type="email" autoComplete="email" /></Field>
              <Field label="Guest tracking code"><Input name="token" type="password" autoComplete="off" /></Field>
            </>
          )}
          <Button type="submit" size="lg" className="justify-self-start sm:col-span-2" disabled={!ready} loading={busy}>{busy ? "Looking up order…" : "Track order"}</Button>
        </form>
      </Card>
      {error && <Alert>{error}</Alert>}
      {result && (
        <section aria-live="polite">
          <Card className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="break-all text-2xl font-bold">{result.order_number}</h2>
              <StatusBadge status={result.order_status} />
            </div>
            {result.expected_delivery_date && !FINISHED.includes(result.order_status) && (
              <p className="text-sm text-muted-foreground">
                Expected delivery:{" "}
                <span className="font-semibold text-foreground">{formatDate(result.expected_delivery_date)}</span>
                {result.estimated_days ? ` (${result.estimated_days} days)` : ""}
              </p>
            )}
            {shipment ? (
              <div className="border-t border-border pt-6">
                <div className="flex items-start gap-4">
                  <span className="grid size-11 shrink-0 place-items-center rounded-md bg-muted text-primary"><icons.delivery size={20} aria-hidden="true" /></span>
                  <div className="min-w-0 space-y-1">
                    <p className="font-semibold">{statusLabel(shipment.status)}</p>
                    {shipment.awb_number && <p className="break-words text-sm text-muted-foreground">{shipment.courier} · {shipment.awb_number}</p>}
                  </div>
                </div>
                {shipment.events.length > 0 && (
                  <ol aria-label="Delivery updates" className="ml-5 mt-6 space-y-6 border-l border-border pl-8">
                    {shipment.events.map((event, index) => (
                      <li key={index} className="relative text-sm">
                        <span aria-hidden="true" className="absolute -left-[2.35rem] top-1 size-2.5 rounded-full bg-primary" />
                        <p className="font-semibold">{courierUpdate(event).title}</p>
                        <p className="text-muted-foreground">{courierUpdate(event).detail}</p>
                        <time dateTime={event.occurred_at} className="text-muted-foreground">{formatDateTime(event.occurred_at)}</time>
                      </li>
                    ))}
                  </ol>
                )}
              </div>
            ) : <p className="text-muted-foreground">Tracking updates will appear once the order ships.</p>}
          </Card>
        </section>
      )}
    </div>
  );
}
