"use client";

import { PaymentCheckout } from "@/components/storefront/PaymentCheckout";

import React, { useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";
import { SavedAddressSelect } from "@/components/address/SavedAddressSelect";
import { stateAfterPinChange } from "@/components/address/pinState";
import { StateSelect } from "@/components/address/StateSelect";
import { deliveryAddress, findSaved, useSavedAddresses } from "@/components/address/useSavedAddresses";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/services/api";
import {
  acceptQuote,
  checkoutQuote,
  getCustomerQuote,
  type QuoteCheckoutResponse,
  type QuoteRequestDto,
  requestQuoteRevision,
} from "@/services/quotations";

export default function QuoteDetailPage() {
  const params = useParams<{ id: string }>();
  const quoteId = params?.id;

  const [quote, setQuote] = useState<QuoteRequestDto | null>(null);
  const [error, setError] = useState("");
  const [revisionNotes, setRevisionNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [checkoutInfo, setCheckoutInfo] = useState<QuoteCheckoutResponse | null>(null);

  const [address, setAddress] = useState({
    recipient_name: "",
    phone: "",
    line1: "",
    line2: "",
    city: "",
    state: "",
    pin_code: "",
  });

  const [saveAddress, setSaveAddress] = useState(true);
  const edited = useRef(false);
  const { addresses: saved, error: savedError } = useSavedAddresses(quote?.status === "accepted", (addresses) => {
    const preferred = addresses.find((entry) => entry.is_default);
    if (preferred && !edited.current) setAddress(deliveryAddress(preferred));
  });
  const canSave = !!saved && !findSaved(saved, address);

  useEffect(() => {
    if (!quoteId) return;
    getCustomerQuote(quoteId)
      .then(setQuote)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Could not load quote.")
      );
  }, [quoteId]);

  async function handleAccept() {
    if (!quote) return;
    setBusy(true);
    setError("");
    try {
      setQuote(await acceptQuote(quote.id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not accept quote.");
    } finally {
      setBusy(false);
    }
  }

  async function handleRevision(e: React.FormEvent) {
    e.preventDefault();
    if (!quote || !revisionNotes.trim()) return;
    setBusy(true);
    setError("");
    try {
      setQuote(await requestQuoteRevision(quote.id, revisionNotes));
      setRevisionNotes("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not request revision.");
    } finally {
      setBusy(false);
    }
  }

  async function handlePay(e: React.FormEvent) {
    e.preventDefault();
    if (!quote) return;
    setBusy(true);
    setError("");
    try {
      const checkout = await checkoutQuote(quote.id, { ...address, save_address: canSave && saveAddress });
      setCheckoutInfo(checkout);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Payment failed.");
    } finally {
      setBusy(false);
    }
  }

  if (error && !quote) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-8">
        <p role="alert" className="text-sm text-red-700 dark:text-red-400">
          {error}
        </p>
      </div>
    );
  }

  if (!quote) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-8">
        <p className="text-sm text-muted-foreground">Loading quote...</p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold text-foreground">{quote.quote_number}</h1>
          <p className="text-sm text-muted-foreground">
            Current Status: <strong className="text-foreground">{quote.status}</strong>
          </p>
        </div>
        {quote.final_total_inr && (
          <div className="text-right">
            <p className="text-xs text-muted-foreground">Quoted Total (incl. {Number(quote.gst_amount_inr) > 0 && "GST & "}shipping)</p>
            <p className="text-xl font-bold text-foreground">INR {quote.final_total_inr}</p>
          </div>
        )}
      </div>

      {error && (
        <p role="alert" className="text-sm text-red-700 dark:text-red-400">
          {error}
        </p>
      )}

      {quote.staff_notes && (
        <section className="rounded-xl border border-border bg-surface p-4 text-sm">
          <h2 className="font-semibold text-foreground">Quotation Manager Notes</h2>
          <p className="mt-1 text-muted-foreground">{quote.staff_notes}</p>
        </section>
      )}

      {quote.status === "quoted" && (
        <section className="rounded-xl border border-border bg-surface p-4 space-y-4">
          <h2 className="font-semibold text-foreground">Review Quote</h2>
          <div className="flex flex-wrap gap-3">
            <Button onClick={handleAccept} disabled={busy}>
              Accept Quote
            </Button>
          </div>
          <form onSubmit={handleRevision} className="space-y-2">
            <label htmlFor="revision-notes" className="block text-sm font-medium text-foreground">
              Request Revision
            </label>
            <textarea
              id="revision-notes"
              rows={2}
              value={revisionNotes}
              onChange={(e) => setRevisionNotes(e.target.value)}
              placeholder="Describe the changes you need..."
              className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
            />
            <Button type="submit" variant="outline" disabled={busy || !revisionNotes.trim()}>
              Request Revision
            </Button>
          </form>
        </section>
      )}

      {quote.status === "accepted" && (
        <form onSubmit={handlePay} onChange={() => { edited.current = true; }} className="rounded-xl border border-border bg-surface p-4 space-y-3">
          <h2 className="font-semibold text-foreground">Shipping Address &amp; Payment</h2>
          <SavedAddressSelect saved={saved} error={savedError} current={address} onSelect={setAddress} />
          <div className="grid gap-3 sm:grid-cols-2">
            <input
              required
              placeholder="Recipient Name"
              value={address.recipient_name}
              onChange={(e) => setAddress({ ...address, recipient_name: e.target.value })}
              className="rounded-md border border-border bg-background px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Phone"
              value={address.phone}
              onChange={(e) => setAddress({ ...address, phone: e.target.value })}
              className="rounded-md border border-border bg-background px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Address Line 1"
              value={address.line1}
              onChange={(e) => setAddress({ ...address, line1: e.target.value })}
              className="rounded-md border border-border bg-background px-3 py-2 text-sm sm:col-span-2"
            />
            <input
              placeholder="Apartment, suite or landmark (optional)"
              value={address.line2}
              onChange={(e) => setAddress({ ...address, line2: e.target.value })}
              className="rounded-md border border-border bg-background px-3 py-2 text-sm sm:col-span-2"
            />
            <input
              required
              placeholder="City"
              value={address.city}
              onChange={(e) => setAddress({ ...address, city: e.target.value })}
              className="rounded-md border border-border bg-background px-3 py-2 text-sm"
            />
            <StateSelect
              required
              aria-label="State"
              value={address.state}
              onChange={(e) => setAddress({ ...address, state: e.target.value })}
              className="rounded-md border border-border bg-background px-3 py-2 text-sm"
            />
            <input
              required
              pattern="[1-9][0-9]{5}"
              title="6 digits, not starting with 0"
              placeholder="6-digit PIN Code"
              value={address.pin_code}
              onChange={(e) => setAddress({ ...address, pin_code: e.target.value, state: stateAfterPinChange(address.pin_code, e.target.value, address.state) })}
              className="rounded-md border border-border bg-background px-3 py-2 text-sm"
            />
          </div>
          {canSave && !checkoutInfo && (
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" checked={saveAddress} onChange={(e) => setSaveAddress(e.target.checked)} />
              Save this address to my account
            </label>
          )}
          {checkoutInfo ? (
            <div className="space-y-3">
              <p className="text-sm text-muted-foreground">Order <strong>{checkoutInfo.order_number}</strong></p>
              <PaymentCheckout payment={checkoutInfo.payment} />
            </div>
          ) : (
            <Button type="submit" disabled={busy}>
              {busy ? "Preparing checkout…" : `Continue to payment · ₹${quote.final_total_inr}`}
            </Button>
          )}
        </form>
      )}

      <section className="rounded-xl border border-border bg-surface p-4">
        <h2 className="font-semibold text-foreground mb-3">Status History</h2>
        <ul className="space-y-2 text-xs text-muted-foreground">
          {quote.status_history.map((h) => (
            <li key={h.id} className="flex justify-between border-b border-border pb-1.5">
              <span>
                <strong className="text-foreground">{h.to_status}</strong>
                {h.reason ? ` — ${h.reason}` : ""}
              </span>
              <span>{new Date(h.created_at).toLocaleString()}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
