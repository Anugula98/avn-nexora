"use client";

import { useEffect, useRef, useState } from "react";
import { useParams } from "next/navigation";
import { LiveNote } from "@/components/account/LiveNote";
import { ProgressSteps } from "@/components/account/ProgressSteps";
import { RecordSummary } from "@/components/account/RecordSummary";
import { AddressFields } from "@/components/address/AddressFields";
import { SavedAddressSelect } from "@/components/address/SavedAddressSelect";
import { deliveryAddress, findSaved, useSavedAddresses, type DeliveryAddress } from "@/components/address/useSavedAddresses";
import { PaymentCheckout } from "@/components/storefront/PaymentCheckout";
import { Alert } from "@/components/ui/alert";
import { StatusBadge, statusLabel } from "@/components/ui/badge";
import { Breadcrumb } from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Field } from "@/components/ui/field";
import { Loading, Skeleton, SkeletonRows } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { Textarea } from "@/components/ui/textarea";
import { usePolling } from "@/hooks/usePolling";
import { ACCOUNT_POLL_MS, isQuoteOpen, quoteSteps } from "@/lib/accountRecords";
import { formatDate, formatDateTime } from "@/lib/date";
import { useOrderingPaused } from "@/hooks/useOrderingPaused";
import { formatPrice } from "@/lib/price";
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
  const orderingPaused = useOrderingPaused();
  const [checkoutInfo, setCheckoutInfo] = useState<QuoteCheckoutResponse | null>(null);

  const [address, setAddress] = useState<DeliveryAddress>({
    recipient_name: "",
    phone: "",
    line1: "",
    line2: "",
    city: "",
    state: "",
    pin_code: "",
  });

  const [saveAddress, setSaveAddress] = useState(false); // never ticked for the customer (DARK_PATTERN_AUDIT.md)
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

  // Only while the shop has to act: a refresh must not disturb a customer who is accepting or paying.
  const live = !!quote && isQuoteOpen(quote);
  usePolling(async (signal) => {
    const latest = await getCustomerQuote(quoteId, signal);
    if (!signal.aborted) setQuote(latest);
  }, live, false, ACCOUNT_POLL_MS);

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

  if (!quote) {
    return (
      <div className="mx-auto max-w-5xl py-4">
        {error ? <ErrorState title="This quotation could not be loaded" text={error} heading="h1" /> : (
          <Loading label="Loading quote…" className="space-y-6"><Skeleton className="h-12 w-64" /><SkeletonRows /></Loading>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6 py-4">
      <div className="space-y-4">
        <Breadcrumb items={[{ label: "Account", href: "/account" }, { label: "Quotations", href: "/quotes" }, { label: quote.quote_number }]} />
        <RecordSummary
          kind="Quotation" number={quote.quote_number} total={quote.final_total_inr} date={quote.created_at}
          status={<p className="text-sm text-muted-foreground">Current Status: <StatusBadge status={quote.status} className="ml-1" /></p>}
        />
        {error && <Alert>{error}</Alert>}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <h2 className="text-xl font-bold">Progress</h2>
        {live && <LiveNote />}
      </div>
      <ProgressSteps label="Quotation progress" steps={quoteSteps(quote)} />

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        {quote.final_total_inr && (
          <Card className="lg:order-last">
            <h2 className="text-xl font-bold">Price</h2>
            <dl className="mt-4 space-y-3">
              {quote.final_subtotal_inr && <Amount label="Subtotal" value={quote.final_subtotal_inr} />}
              <Amount label="Shipping" value={quote.shipping_inr} />
              {quote.gst_amount_inr && Number(quote.gst_amount_inr) > 0 && <Amount label="GST" value={quote.gst_amount_inr} />}
              <div className="flex items-baseline justify-between gap-4 border-t border-border pt-4">
                <dt className="text-lg font-bold">Total</dt>
                <dd className="font-display text-2xl font-bold tabular-nums">{formatPrice(quote.final_total_inr)}</dd>
              </div>
            </dl>
            {quote.status === "quoted" && formatDate(quote.expires_at) && (
              <p className="mt-4 text-sm text-muted-foreground">This price is valid until {formatDate(quote.expires_at)}.</p>
            )}
          </Card>
        )}

        <div className={quote.final_total_inr ? "space-y-6" : "space-y-6 lg:col-span-2"}>
          {quote.staff_notes && (
            <Card>
              <h2 className="text-xl font-bold">Note from our team</h2>
              <p className="mt-2 whitespace-pre-line text-muted-foreground">{quote.staff_notes}</p>
            </Card>
          )}

          {quote.status === "quoted" && (
            <Card className="space-y-6">
              <div className="space-y-4">
                <h2 className="text-xl font-bold">Is this price right for you?</h2>
                <Button size="lg" onClick={handleAccept} disabled={busy}>Accept Quote</Button>
              </div>
              <form onSubmit={handleRevision} className="space-y-4 border-t border-border pt-6">
                <Field label="Need a change?">
                  <Textarea id="revision-notes" value={revisionNotes} onChange={(e) => setRevisionNotes(e.target.value)} placeholder="Describe the changes you need" />
                </Field>
                <Button type="submit" variant="outline" disabled={busy || !revisionNotes.trim()}>Request Revision</Button>
              </form>
            </Card>
          )}

          {quote.status === "accepted" && (
            <Card>
              {checkoutInfo ? (
                <div className="space-y-4">
                  <div>
                    <h2 className="text-xl font-bold">Payment</h2>
                    <p className="mt-1 text-muted-foreground">Order <strong className="break-all font-mono text-foreground">{checkoutInfo.order_number}</strong></p>
                  </div>
                  <PaymentCheckout payment={checkoutInfo.payment} />
                </div>
              ) : orderingPaused ? (
                <Alert tone="info">Payment is paused for now. Your quotation stays accepted. Please come back soon.</Alert>
              ) : (
                <form onSubmit={handlePay} onChange={() => { edited.current = true; }} className="space-y-4">
                  <h2 className="text-xl font-bold">Delivery address</h2>
                  <SavedAddressSelect saved={saved} error={savedError} current={address} onSelect={setAddress} />
                  <AddressFields value={address} onChange={(changed) => setAddress((now) => ({ ...now, ...changed }))} />
                  {canSave && (
                    <Checkbox checked={saveAddress} onChange={(e) => setSaveAddress(e.target.checked)}>Save this address to my account</Checkbox>
                  )}
                  <Button type="submit" size="lg" loading={busy}>
                    {busy ? "Preparing checkout…" : `Continue to payment · ${formatPrice(quote.final_total_inr ?? 0)}`}
                  </Button>
                </form>
              )}
            </Card>
          )}

          {quote.status_history.length > 0 && (
            <Card>
              <h2 className="text-xl font-bold">History</h2>
              <ol className="mt-2 divide-y divide-border text-sm">
                {quote.status_history.map((step) => (
                  <li key={step.id} className="flex flex-wrap justify-between gap-x-6 gap-y-1 py-3">
                    <span className="min-w-0 break-words">
                      <strong>{statusLabel(step.to_status)}</strong>
                      {step.reason && <span className="text-muted-foreground"> · {step.reason}</span>}
                    </span>
                    <time dateTime={step.created_at} className="text-muted-foreground">{formatDateTime(step.created_at)}</time>
                  </li>
                ))}
              </ol>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}

function Amount({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4 text-muted-foreground">
      <dt>{label}</dt>
      <dd className="tabular-nums">{formatPrice(value)}</dd>
    </div>
  );
}
