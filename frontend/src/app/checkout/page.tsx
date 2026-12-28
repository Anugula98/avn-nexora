"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Alert } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { useOrderingPaused } from "@/hooks/useOrderingPaused";
import { formatPrice } from "@/lib/price";
import { cn } from "@/lib/utils";
import { ApiError, apiRequest } from "@/services/api";
import type { Schema } from "@/services/contract/agreement";
import { PaymentCheckout } from "@/components/storefront/PaymentCheckout";
import { SavedAddressSelect } from "@/components/address/SavedAddressSelect";
import { stateAfterPinChange } from "@/components/address/pinState";
import { StateSelect } from "@/components/address/StateSelect";
import { type DeliveryAddress, deliveryAddress, findSaved, useSavedAddresses } from "@/components/address/useSavedAddresses";
import { getMe, SIGNUP_EMAIL_KEY } from "@/services/auth";
import type { ConfirmedCheckout } from "@/services/responses";
import { CART_CHANGED, getCartBadges } from "@/services/catalog";

// Derived from the backend contract (POST /checkout/sessions/ returns CheckoutSession).
type CheckoutSessionData = Pick<
  Schema["CheckoutSession"],
  | "session_token"
  | "subtotal_inr"
  | "discount_inr"
  | "cgst_inr"
  | "sgst_inr"
  | "igst_inr"
  | "tax_inr"
  | "shipping_inr"
  | "total_inr"
  | "estimated_days"
>;

const STEPS = ["Delivery", "Review", "Payment"];

function Steps({ current }: { current: number }) {
  return (
    <ol aria-label="Checkout steps" className="flex flex-wrap items-center gap-x-3 gap-y-2 text-sm">
      {STEPS.map((name, index) => (
        <li
          key={name} aria-current={index === current ? "step" : undefined}
          className={cn("flex items-center gap-2", index === current ? "font-semibold" : "text-muted-foreground")}
        >
          {index > 0 && <icons.right size={16} className="mr-1 hidden text-muted-foreground sm:block" aria-hidden="true" />}
          <span className={cn("grid size-7 place-items-center rounded-full border", index <= current ? "border-primary text-primary" : "border-input")}>
            {index < current ? <icons.done size={16} aria-label="Done" /> : index + 1}
          </span>
          {name}
        </li>
      ))}
    </ol>
  );
}

function Row({ label, value, muted = false }: { label: string; value: string; muted?: boolean }) {
  return (
    <div className={cn("flex items-baseline justify-between gap-4", muted && "text-muted-foreground")}>
      <span>{label}</span>
      <span className="tabular-nums">{value}</span>
    </div>
  );
}

export default function CheckoutPage() {
  const [email, setEmail] = useState("");
  const [recipientName, setRecipientName] = useState("");
  const [phone, setPhone] = useState("");
  const [line1, setLine1] = useState("");
  const [line2, setLine2] = useState("");
  const [city, setCity] = useState("");
  const [stateName, setStateName] = useState("");
  const [pinCode, setPinCode] = useState("");
  const [couponCode, setCouponCode] = useState("");

  const [session, setSession] = useState<CheckoutSessionData | null>(null);
  const [changes, setChanges] = useState<string[]>([]);
  const [confirmed, setConfirmed] = useState<ConfirmedCheckout | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [signedIn, setSignedIn] = useState(false);
  const router = useRouter();
  const orderingPaused = useOrderingPaused();
  const [saveAddress, setSaveAddress] = useState(true);
  const edited = useRef(false);
  const emailEdited = useRef(false);
  const received = useRef<HTMLHeadingElement>(null);
  const { addresses: saved, error: savedError } = useSavedAddresses(signedIn, (addresses) => {
    const preferred = addresses.find((address) => address.is_default);
    if (preferred && !edited.current) fillAddress(deliveryAddress(preferred));
  });
  const current: DeliveryAddress = {
    recipient_name: recipientName, phone, line1, line2, city, state: stateName, pin_code: pinCode,
  };
  const canSave = signedIn && !!saved && !findSaved(saved, current);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    getCartBadges(controller.signal).then(
      (badges) => {
        if (!active) return;
        if (!badges.cart_count) return router.replace("/cart"); // nothing to pay for
        if (!badges.authenticated) return;
        setSignedIn(true);
        getMe().then(
          ({ user }) => { if (active && !emailEdited.current) setEmail(user.email); },
          () => undefined, // the customer can type it
        );
      },
      () => undefined,
    );
    return () => {
      active = false;
      controller.abort();
    };
  }, [router]);

  // The form is gone after the order: take screen readers and the keyboard to the new heading.
  useEffect(() => { if (confirmed) received.current?.focus(); }, [confirmed]);

  function fillAddress(address: DeliveryAddress) {
    setRecipientName(address.recipient_name);
    setPhone(address.phone);
    setLine1(address.line1);
    setLine2(address.line2);
    setCity(address.city);
    setStateName(address.state);
    setPinCode(address.pin_code);
  }

  async function handleCalculate(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setChanges([]);
    setBusy(true);
    try {
      const res = await apiRequest<CheckoutSessionData>("/checkout/sessions/", {
        method: "POST",
        body: JSON.stringify({
          customer_email: email,
          coupon_code: couponCode,
          address: current,
        }),
      });
      setSession(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not calculate checkout totals.");
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirm(acknowledgeChanges = false) {
    if (!session) return;
    setError(null);
    setBusy(true);
    try {
      const res = await apiRequest<ConfirmedCheckout>(
        `/checkout/sessions/${session.session_token}/confirm/`,
        {
          method: "POST",
          body: JSON.stringify({
            acknowledge_changes: acknowledgeChanges,
            ...(canSave && saveAddress ? { save_address: true } : {}),
          }),
        }
      );
      setConfirmed(res);
      if (typeof window !== "undefined") window.dispatchEvent(new Event(CART_CHANGED));
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && err.details) {
        setChanges((err.details.changes as string[]) || []);
        if (err.details.session) {
          setSession(err.details.session as CheckoutSessionData);
        }
      } else {
        setError(err instanceof ApiError ? err.message : "Could not confirm order.");
      }
    } finally {
      setBusy(false);
    }
  }

  if (confirmed) {
    const { order, payment } = confirmed;
    const orderPage = `/orders/${encodeURIComponent(order.order_number)}`;
    // A signed-in customer goes on to the order's own page; a guest keeps this page and its code.
    const openOrder = () => { if (signedIn) window.setTimeout(() => router.push(orderPage), 1500); };
    return (
      <div className="mx-auto max-w-xl space-y-6 py-4 md:py-8">
        <Steps current={2} />
        <Card className="space-y-6">
          <div className="flex items-start gap-4">
            <span className="grid size-12 shrink-0 place-items-center rounded-lg bg-muted text-primary"><icons.orders size={24} aria-hidden="true" /></span>
            <div className="min-w-0">
              <h1 ref={received} tabIndex={-1} className="text-2xl font-bold tracking-tight outline-none md:text-3xl">Order received</h1>
              <p className="mt-1 text-muted-foreground">
                Order <span className="break-all font-mono font-bold text-foreground">{order.order_number}</span>
              </p>
            </div>
          </div>
          <p className="flex items-baseline justify-between gap-4 border-y border-border py-4">
            <span>Total</span>
            <strong className="font-display text-2xl tabular-nums">{formatPrice(order.total_inr)}</strong>
          </p>
          <PaymentCheckout payment={payment} onPaid={openOrder} />
          {order.lookup_token && (
            <div className="rounded-md bg-muted p-4 text-sm">
              <p className="font-semibold">Guest tracking code</p>
              <code className="mt-1 block select-all break-all text-base">{order.lookup_token}</code>
              <p className="mt-2 text-muted-foreground">Keep this code. You need it, with your email address, to track this order.</p>
            </div>
          )}
          {!signedIn && (
            <div className="rounded-md border border-border p-4 text-sm">
              <p className="font-semibold">Create an account</p>
              <p className="mt-1 text-muted-foreground">
                Use {email || "the same email"} and confirm it: this order then appears under your orders, without the code.
              </p>
              <Link
                href="/register"
                onClick={() => { try { sessionStorage.setItem(SIGNUP_EMAIL_KEY, email); } catch { /* private mode */ } }}
                className={cn(buttonVariants({ variant: "outline" }), "mt-3")}
              >
                Create an account
              </Link>
            </div>
          )}
          <div className="flex flex-wrap gap-3">
            {signedIn ? (
              <Link href={orderPage} className={buttonVariants({ variant: "outline" })}>View your order</Link>
            ) : (
              <Link href={`/tracking?order=${encodeURIComponent(order.order_number)}`} className={buttonVariants({ variant: "outline" })}>Track this order</Link>
            )}
            <Link href="/shop" className={buttonVariants({ variant: "ghost" })}>Continue shopping</Link>
          </div>
        </Card>
      </div>
    );
  }

  if (orderingPaused) {
    return (
      <div className="mx-auto max-w-xl space-y-6 py-4">
        <h1 className="text-3xl font-bold tracking-tight md:text-4xl">Checkout</h1>
        <Alert tone="info">Ordering is paused for now. Your cart stays as it is. Please come back soon.</Alert>
        <Link href="/shop" className={buttonVariants({ variant: "outline" })}>Continue shopping</Link>
      </div>
    );
  }

  return (
    <div className="space-y-6 py-4">
      <div className="space-y-4">
        <h1 className="text-3xl font-bold tracking-tight md:text-4xl">Checkout</h1>
        <Steps current={session ? 1 : 0} />
      </div>
      {error && <Alert>{error}</Alert>}
      {changes.length > 0 && (
        <Alert tone="warning">
          <p className="font-semibold">Cart prices or stock changed:</p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {changes.map((c, i) => (
              <li key={i}>{c}</li>
            ))}
          </ul>
          <Button type="button" className="mt-3" onClick={() => handleConfirm(true)} loading={busy}>
            Accept Updated Totals &amp; Continue to Payment
          </Button>
        </Alert>
      )}

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
        <Card>
          <form onSubmit={handleCalculate} onChange={() => { edited.current = true; setSession(null); setChanges([]); }} className="space-y-8">
            <section className="space-y-4">
              <div>
                <h2 className="text-xl font-bold">Contact</h2>
                <p className="mt-1 text-sm text-muted-foreground">You can order without an account.</p>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Email">
                  <Input id="chk-email" type="email" autoComplete="email" required value={email} onChange={(e) => { emailEdited.current = true; setEmail(e.target.value); }} />
                </Field>
                <Field label="Phone">
                  <Input id="chk-phone" type="tel" autoComplete="tel" required value={phone} onChange={(e) => setPhone(e.target.value)} />
                </Field>
              </div>
            </section>

            <section className="space-y-4">
              <h2 className="text-xl font-bold">Delivery address</h2>
              <SavedAddressSelect saved={saved} error={savedError} current={current} onSelect={fillAddress} />
              <Field label="Recipient Name">
                <Input id="chk-name" autoComplete="name" required value={recipientName} onChange={(e) => setRecipientName(e.target.value)} />
              </Field>
              <Field label="Address">
                <Input id="chk-line1" required autoComplete="address-line1" value={line1} onChange={(e) => setLine1(e.target.value)} />
              </Field>
              <Field label="Apartment, suite or landmark (optional)">
                <Input id="chk-line2" autoComplete="address-line2" value={line2} onChange={(e) => setLine2(e.target.value)} />
              </Field>
              <div className="grid gap-4 sm:grid-cols-3">
                <Field label="PIN Code">
                  <Input id="chk-pin" required pattern="[1-9][0-9]{5}" title="6 digits, not starting with 0" inputMode="numeric" autoComplete="postal-code" maxLength={6} value={pinCode} onChange={(e) => { setStateName(stateAfterPinChange(pinCode, e.target.value, stateName)); setPinCode(e.target.value); }} />
                </Field>
                <Field label="City">
                  <Input id="chk-city" autoComplete="address-level2" required value={city} onChange={(e) => setCity(e.target.value)} />
                </Field>
                <Field label="State">
                  <StateSelect id="chk-state" required value={stateName} onChange={(e) => setStateName(e.target.value)} />
                </Field>
              </div>
            </section>

            <Field label="Coupon Code (optional)" className="sm:max-w-sm">
              <Input id="chk-coupon" value={couponCode} onChange={(e) => setCouponCode(e.target.value)} />
            </Field>
            <Button type="submit" size="lg" variant={session ? "outline" : "default"} className="w-full" loading={busy && !session}>
              {busy && !session ? "Calculating…" : "Calculate total"}
            </Button>
          </form>
        </Card>

        <Card className="lg:sticky lg:top-4">
          <CardHeader>
            <CardTitle>Order Summary</CardTitle>
            {session && <CardDescription>Check the total, then confirm your order.</CardDescription>}
          </CardHeader>
          {!session ? (
            <p className="text-sm text-muted-foreground">
              Enter your delivery address and PIN code to see the shipping charge and the total.
            </p>
          ) : (
            <div className="space-y-3">
              <Row label="Subtotal" value={formatPrice(session.subtotal_inr)} />
              {Number(session.discount_inr) > 0 && (
                <div className="flex items-baseline justify-between gap-4 text-success">
                  <span>Discount</span>
                  <span className="tabular-nums">-{formatPrice(session.discount_inr)}</span>
                </div>
              )}
              {Number(session.cgst_inr) > 0 || Number(session.sgst_inr) > 0 ? (
                <>
                  <Row label="CGST" value={formatPrice(session.cgst_inr)} muted />
                  <Row label="SGST" value={formatPrice(session.sgst_inr)} muted />
                </>
              ) : Number(session.igst_inr) > 0 && (
                <Row label="IGST" value={formatPrice(session.igst_inr)} muted />
              )}
              <Row label={`Shipping (est. ${session.estimated_days} days)`} value={formatPrice(session.shipping_inr)} />
              <div className="flex items-baseline justify-between gap-4 border-t border-border pt-4">
                <span className="text-lg font-bold">Total</span>
                <strong className="font-display text-2xl tabular-nums">{formatPrice(session.total_inr)}</strong>
              </div>
              {canSave && (
                <Checkbox checked={saveAddress} onChange={(e) => setSaveAddress(e.target.checked)}>
                  Save this address to my account
                </Checkbox>
              )}
              <Button type="button" size="lg" className="w-full" loading={busy} onClick={() => handleConfirm(false)}>
                Confirm Order &amp; Proceed to Payment
              </Button>
              <p className="flex items-start gap-2 text-sm text-muted-foreground">
                <icons.securePayment size={16} className="mt-0.5 shrink-0" aria-hidden="true" />
                You pay on the next step, by UPI, card, net banking or wallet through Razorpay.
              </p>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
