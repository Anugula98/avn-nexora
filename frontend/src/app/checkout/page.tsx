"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, apiRequest } from "@/services/api";
import type { Schema } from "@/services/contract/agreement";
import { PaymentCheckout, type CheckoutPayment } from "@/components/storefront/PaymentCheckout";
import { SavedAddressSelect } from "@/components/address/SavedAddressSelect";
import { stateAfterPinChange } from "@/components/address/pinState";
import { StateInput } from "@/components/address/StateInput";
import { type DeliveryAddress, deliveryAddress, findSaved, useSavedAddresses } from "@/components/address/useSavedAddresses";
import { getMe } from "@/services/auth";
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

interface ConfirmResult {
  order: { order_number: string; total_inr: string; status: string; lookup_token?: string };
  payment: CheckoutPayment;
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
  const [confirmed, setConfirmed] = useState<ConfirmResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [signedIn, setSignedIn] = useState(false);
  const [saveAddress, setSaveAddress] = useState(true);
  const edited = useRef(false);
  const emailEdited = useRef(false);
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
        if (!active || !badges.authenticated) return;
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
  }, []);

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
      const res = await apiRequest<ConfirmResult>(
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
    return (
      <div className="mx-auto max-w-lg py-8">
        <Card>
          <CardHeader>
            <CardTitle>Order received</CardTitle>
            <CardDescription>
              Order <span className="font-mono font-bold text-foreground">{confirmed.order.order_number}</span>
            </CardDescription>
          </CardHeader>
          <div className="space-y-2 text-sm">
            <p>Total: <span className="font-bold text-primary">₹{confirmed.order.total_inr}</span></p>
            <PaymentCheckout payment={confirmed.payment} />
            {confirmed.order.lookup_token && (
              <p>Guest tracking code <code className="ml-1 break-all">{confirmed.order.lookup_token}</code></p>
            )}
            <Link href={`/tracking?order=${encodeURIComponent(confirmed.order.order_number)}`} className="inline-flex text-sm font-semibold text-primary underline">Track this order</Link>
          </div>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Checkout</h1>
      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}
      {changes.length > 0 && (
        <div role="status" className="rounded-md border border-amber-500/40 bg-amber-500/10 p-4 space-y-2 text-sm">
          <p className="font-semibold">Cart prices or stock changed:</p>
          <ul className="list-disc pl-5">
            {changes.map((c, i) => (
              <li key={i}>{c}</li>
            ))}
          </ul>
          <Button type="button" onClick={() => handleConfirm(true)} disabled={busy}>
            Accept Updated Totals &amp; Continue to Payment
          </Button>
        </div>
      )}

      <div className="grid gap-8 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Delivery &amp; Contact</CardTitle>
            <CardDescription>Guest and signed-in checkout supported.</CardDescription>
          </CardHeader>
          <form onSubmit={handleCalculate} onChange={() => { edited.current = true; setSession(null); setChanges([]); }} className="space-y-3">
            <SavedAddressSelect saved={saved} error={savedError} current={current} onSelect={fillAddress} />
            <div>
              <Label htmlFor="chk-email">Email</Label>
              <Input id="chk-email" type="email" autoComplete="email" required value={email} onChange={(e) => { emailEdited.current = true; setEmail(e.target.value); }} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label htmlFor="chk-name">Recipient Name</Label>
                <Input id="chk-name" required value={recipientName} onChange={(e) => setRecipientName(e.target.value)} />
              </div>
              <div>
                <Label htmlFor="chk-phone">Phone</Label>
                <Input id="chk-phone" type="tel" autoComplete="tel" required value={phone} onChange={(e) => setPhone(e.target.value)} />
              </div>
            </div>
            <div>
              <Label htmlFor="chk-line1">Address</Label>
              <Input id="chk-line1" required autoComplete="address-line1" value={line1} onChange={(e) => setLine1(e.target.value)} />
            </div>
            <div>
              <Label htmlFor="chk-line2">Apartment, suite or landmark (optional)</Label>
              <Input id="chk-line2" autoComplete="address-line2" value={line2} onChange={(e) => setLine2(e.target.value)} />
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <Label htmlFor="chk-city">City</Label>
                <Input id="chk-city" required value={city} onChange={(e) => setCity(e.target.value)} />
              </div>
              <div>
                <Label htmlFor="chk-state">State</Label>
                <StateInput id="chk-state" required value={stateName} onChange={(e) => setStateName(e.target.value)} />
              </div>
              <div>
                <Label htmlFor="chk-pin">PIN Code</Label>
                <Input id="chk-pin" required pattern="[1-9][0-9]{5}" inputMode="numeric" autoComplete="postal-code" maxLength={6} value={pinCode} onChange={(e) => { setStateName(stateAfterPinChange(pinCode, e.target.value, stateName)); setPinCode(e.target.value); }} />
              </div>
            </div>
            <div>
              <Label htmlFor="chk-coupon">Coupon Code (optional)</Label>
              <Input id="chk-coupon" value={couponCode} onChange={(e) => setCouponCode(e.target.value)} />
            </div>
            <Button type="submit" className="w-full" disabled={busy}>
              {busy ? "Calculating..." : "Calculate Shipping & GST"}
            </Button>
          </form>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Order Summary</CardTitle>
            <CardDescription>GST split and delivery estimate.</CardDescription>
          </CardHeader>
          {!session ? (
            <p className="text-sm text-muted-foreground">
              Enter your delivery address and PIN code to calculate shipping and GST.
            </p>
          ) : (
            <div className="space-y-3 text-sm">
              <div className="flex justify-between">
                <span>Subtotal</span>
                <span>₹{session.subtotal_inr}</span>
              </div>
              <div className="flex justify-between text-primary">
                <span>Discount</span>
                <span>-₹{session.discount_inr}</span>
              </div>
              {Number(session.cgst_inr) > 0 || Number(session.sgst_inr) > 0 ? (
                <>
                  <div className="flex justify-between text-muted-foreground">
                    <span>CGST</span>
                    <span>₹{session.cgst_inr}</span>
                  </div>
                  <div className="flex justify-between text-muted-foreground">
                    <span>SGST</span>
                    <span>₹{session.sgst_inr}</span>
                  </div>
                </>
              ) : (
                <div className="flex justify-between text-muted-foreground">
                  <span>IGST</span>
                  <span>₹{session.igst_inr}</span>
                </div>
              )}
              <div className="flex justify-between">
                <span>Shipping (est. {session.estimated_days} days)</span>
                <span>₹{session.shipping_inr}</span>
              </div>
              <div className="flex justify-between border-t border-border pt-3 text-lg font-bold">
                <span>Total</span>
                <span className="text-primary">₹{session.total_inr}</span>
              </div>
              {canSave && (
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={saveAddress} onChange={(e) => setSaveAddress(e.target.checked)} />
                  Save this address to my account
                </label>
              )}
              <Button
                type="button"
                className="w-full"
                disabled={busy}
                onClick={() => handleConfirm(false)}
              >
                Confirm Order &amp; Proceed to Payment
              </Button>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
