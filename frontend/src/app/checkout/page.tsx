"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { stateAfterPinChange } from "@/components/address/pinState";
import { StateSelect } from "@/components/address/StateSelect";
import { type DeliveryAddress, deliveryAddress, findSaved, useSavedAddresses } from "@/components/address/useSavedAddresses";
import { ActionBar } from "@/components/checkout/ActionBar";
import { CouponBox } from "@/components/checkout/CouponBox";
import { fromCart, fromOrder, isPrinted } from "@/components/checkout/lines";
import { OrderSummary } from "@/components/checkout/OrderSummary";
import { AddressText, GuestCode, Info, PaidOrder } from "@/components/checkout/PaidOrder";
import { SavedAddressChoice } from "@/components/checkout/SavedAddressChoice";
import { Steps } from "@/components/checkout/Steps";
import { PaymentCheckout } from "@/components/storefront/PaymentCheckout";
import { Alert } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Field } from "@/components/ui/field";
import { icons } from "@/components/ui/icons";
import { Input } from "@/components/ui/input";
import { useOrderingPaused } from "@/hooks/useOrderingPaused";
import { formatLongDate } from "@/lib/date";
import { formatPrice, sumWithGst } from "@/lib/price";
import { cn } from "@/lib/utils";
import { ApiError, apiRequest } from "@/services/api";
import { type Address, getMe, updateAddress } from "@/services/auth";
import { CART_CHANGED, getCart, getCartBadges, type CartSummary } from "@/services/catalog";
import type { Schema } from "@/services/contract/agreement";
import type { ConfirmedCheckout } from "@/services/responses";

// Derived from the backend contract (POST /checkout/sessions/ returns CheckoutSession).
type CheckoutSessionData = Pick<
  Schema["CheckoutSession"],
  | "session_token"
  | "coupon_code"
  | "subtotal_inr"
  | "discount_inr"
  | "cgst_inr"
  | "sgst_inr"
  | "igst_inr"
  | "tax_inr"
  | "shipping_inr"
  | "total_inr"
  | "expected_delivery_date"
>;

const EMPTY: DeliveryAddress = { recipient_name: "", phone: "", line1: "", line2: "", city: "", state: "", pin_code: "" };
const CARD = "checkout-card p-4 sm:p-6";

export default function CheckoutPage() {
  const [email, setEmail] = useState("");
  const [address, setAddress] = useState<DeliveryAddress>(EMPTY);
  const [chosenId, setChosenId] = useState<Address["id"] | null>(null);
  const [editing, setEditing] = useState(false); // the chosen saved address
  const [couponCode, setCouponCode] = useState("");
  const [cart, setCart] = useState<CartSummary | null>(null);

  const [session, setSession] = useState<CheckoutSessionData | null>(null);
  const [changes, setChanges] = useState<string[]>([]);
  const [confirmed, setConfirmed] = useState<ConfirmedCheckout | null>(null);
  const [waiting, setWaiting] = useState(false);
  const [paid, setPaid] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [signedIn, setSignedIn] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [notAccepted, setNotAccepted] = useState(false);
  const [saveAddress, setSaveAddress] = useState(false); // never ticked for the customer (DARK_PATTERN_AUDIT.md)
  const router = useRouter();
  const orderingPaused = useOrderingPaused();
  const edited = useRef(false);
  const emailEdited = useRef(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const problem = useRef<HTMLDivElement>(null);
  const editHeading = useRef<HTMLHeadingElement>(null);
  const { addresses: saved, error: savedError, refresh } = useSavedAddresses(signedIn, (addresses) => {
    const preferred = addresses.find((entry) => entry.is_default);
    if (preferred && !edited.current) choose(preferred);
  });
  const chosen = saved?.find((entry) => entry.id === chosenId);
  const canSave = signedIn && !!saved && !chosen && !findSaved(saved, address);
  const change = (values: Partial<DeliveryAddress>) => setAddress((now) => ({ ...now, ...values }));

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

  // The products beside the form. The checkout also works without them.
  const showCart = () => getCart().then(setCart, () => undefined);
  useEffect(() => { void showCart(); }, []);

  // Each step replaces the one before: take screen readers and the keyboard to its heading.
  const step = paid ? "paid" : confirmed ? "payment" : session ? "review" : "delivery";
  const shown = useRef(step);
  useEffect(() => {
    if (shown.current === step) return;
    shown.current = step;
    window.scrollTo?.(0, 0);
    heading.current?.focus({ preventScroll: true });
  }, [step]);
  // The fields open below the cards: go there.
  useEffect(() => { if (editing) editHeading.current?.focus(); }, [editing, chosenId]);
  // The button is far below the message.
  useEffect(() => { if (error || changes.length) problem.current?.scrollIntoView?.({ block: "center" }); }, [error, changes]);

  function choose(entry?: Address, edit = false) {
    setChosenId(entry?.id ?? null);
    setEditing(edit);
    setError(null);
    // The name and the phone number are often the same for a new address.
    setAddress((now) => (entry ? deliveryAddress(entry) : { ...EMPTY, recipient_name: now.recipient_name, phone: now.phone }));
  }

  /** Puts the changed address in the account too, so that the next order has it. */
  async function saveChanges() {
    if (!chosen) return;
    await updateAddress(chosen.id, address);
    await refresh();
    setEditing(false);
  }

  const calculate = (coupon: string) => apiRequest<CheckoutSessionData>("/checkout/sessions/", {
    method: "POST",
    body: JSON.stringify({ customer_email: email, coupon_code: coupon, address }),
  });

  async function toReview(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (editing) await saveChanges();
      setSession(await calculate(couponCode));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not calculate checkout totals.");
    } finally {
      setBusy(false);
    }
  }

  function toDelivery() {
    setSession(null);
    setChanges([]);
    setError(null);
  }

  /** On the review step: the total with this code, or why the code does not work. */
  async function applyCoupon(code: string): Promise<string> {
    try {
      setSession(await calculate(code));
      setChanges([]);
      return "";
    } catch (err) {
      return err instanceof ApiError ? err.message : "The code could not be checked.";
    }
  }

  async function placeOrder() {
    if (!session) return;
    if (!accepted) return setNotAccepted(true);
    setError(null);
    setBusy(true);
    try {
      const res = await apiRequest<ConfirmedCheckout>(
        `/checkout/sessions/${session.session_token}/confirm/`,
        {
          method: "POST",
          body: JSON.stringify({
            acknowledge_changes: changes.length > 0,
            ...(canSave && saveAddress ? { save_address: true } : {}),
          }),
        }
      );
      setChanges([]);
      setConfirmed(res);
      window.dispatchEvent(new Event(CART_CHANGED));
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && err.details) {
        setChanges((err.details.changes as string[]) || []);
        if (err.details.session) setSession(err.details.session as CheckoutSessionData);
        void showCart(); // with the new prices
      } else {
        setError(err instanceof ApiError ? err.message : "Could not confirm order.");
      }
    } finally {
      setBusy(false);
    }
  }

  if (confirmed && paid) {
    return <div className="mx-auto max-w-6xl"><PaidOrder order={confirmed.order} signedIn={signedIn} heading={heading} /></div>;
  }

  if (orderingPaused && !confirmed) {
    return (
      <div className="mx-auto max-w-xl space-y-6 py-4">
        <h1 className="text-3xl font-bold tracking-tight md:text-4xl">Checkout</h1>
        <Alert tone="info">Ordering is paused for now. Your cart stays as it is. Please come back soon.</Alert>
        <Link href="/shop" className={buttonVariants({ variant: "outline" })}>Continue shopping</Link>
      </div>
    );
  }

  const order = confirmed?.order;
  const lines = order ? order.lines.map(fromOrder) : cart?.items.map(fromCart) ?? [];
  const totals = order ?? session;
  const total = totals && formatPrice(totals.total_inr);
  const delivery = formatLongDate(session?.expected_delivery_date);
  const title = (text: string, note: React.ReactNode) => (
    <div>
      <h1 ref={heading} tabIndex={-1} className="text-3xl font-bold tracking-tight outline-none md:text-4xl">{text}</h1>
      <p className="mt-2 text-muted-foreground">{note}</p>
    </div>
  );
  const changeButton = (what: string) => (
    <Button variant="ghost" size="sm" className="shrink-0 text-primary underline underline-offset-4" onClick={toDelivery} aria-label={`Change ${what}`}>Change</Button>
  );

  return (
    <div className="mx-auto max-w-6xl space-y-6 wide:space-y-8">
      <Steps current={["delivery", "review", "payment"].indexOf(step)} />
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 wide:grid-cols-[minmax(0,1fr)_24.5rem] wide:gap-8">
        <div className="min-w-0 space-y-6">
          {step === "delivery" && (
            <form
              onSubmit={toReview} className="space-y-6"
              onChange={() => { edited.current = true; }}
            >
              {title("Where should we send it?", signedIn ? "The address is on the parcel, so please check it." : (
                <>You can order without an account. <Link href="/login?next=/checkout" className="font-semibold text-primary underline underline-offset-4">Sign in</Link> to use a saved address.</>
              ))}
              <div ref={problem}>{error && <Alert>{error}</Alert>}</div>
              <section className={cn(CARD, "space-y-4")}>
                <h2 className="text-xl font-bold">Contact</h2>
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field label="Email" hint="Your confirmation goes here.">
                    <Input id="chk-email" type="email" autoComplete="email" required value={email} onChange={(e) => { emailEdited.current = true; setEmail(e.target.value); }} />
                  </Field>
                  <Field label="Mobile number" hint="The courier calls this number.">
                    <Input id="chk-phone" type="tel" autoComplete="tel" required value={address.phone} onChange={(e) => change({ phone: e.target.value })} />
                  </Field>
                </div>
              </section>
              <section className={cn(CARD, "space-y-4")}>
                <h2 className="text-xl font-bold">Delivery address</h2>
                {savedError && !saved && (
                  <p role="status" className="text-sm text-muted-foreground">Your saved addresses could not be loaded. You can still type the address.</p>
                )}
                {!!saved?.length && <SavedAddressChoice saved={saved} chosen={chosen} onChoose={choose} onEdit={(entry) => choose(entry, true)} />}
                {(!chosen || editing) && (
                  <>
                    {chosen && (
                      <div className="flex flex-wrap items-center justify-between gap-x-4 border-t border-border pt-4">
                        <div>
                          <h3 ref={editHeading} tabIndex={-1} className="text-lg font-bold outline-none">Edit “{chosen.label}”</h3>
                          <p className="text-sm text-muted-foreground">Your changes are saved to your account when you continue.</p>
                        </div>
                        <Button type="button" variant="ghost" size="sm" className="text-primary underline underline-offset-4" onClick={() => choose(chosen)}>Cancel changes</Button>
                      </div>
                    )}
                    <Field label="Full name">
                      <Input id="chk-name" autoComplete="name" required value={address.recipient_name} onChange={(e) => change({ recipient_name: e.target.value })} />
                    </Field>
                    <Field label="Flat, house number and street">
                      <Input id="chk-line1" required autoComplete="address-line1" value={address.line1} onChange={(e) => change({ line1: e.target.value })} />
                    </Field>
                    <Field label="Area or landmark (optional)">
                      <Input id="chk-line2" autoComplete="address-line2" value={address.line2} onChange={(e) => change({ line2: e.target.value })} />
                    </Field>
                    <div className="grid gap-4 sm:grid-cols-3">
                      <Field label="PIN code">
                        <Input
                          id="chk-pin" required pattern="[1-9][0-9]{5}" title="6 digits, not starting with 0" inputMode="numeric" autoComplete="postal-code" maxLength={6}
                          value={address.pin_code}
                          onChange={(e) => change({ pin_code: e.target.value, state: stateAfterPinChange(address.pin_code, e.target.value, address.state) })}
                        />
                      </Field>
                      <Field label="City">
                        <Input id="chk-city" autoComplete="address-level2" required value={address.city} onChange={(e) => change({ city: e.target.value })} />
                      </Field>
                      <Field label="State">
                        <StateSelect id="chk-state" required value={address.state} onChange={(e) => change({ state: e.target.value })} />
                      </Field>
                    </div>
                  </>
                )}
                {canSave && (
                  <Checkbox checked={saveAddress} onChange={(e) => setSaveAddress(e.target.checked)}>Save this address to my account</Checkbox>
                )}
              </section>
              <ActionBar label="Before delivery" total={cart ? formatPrice(sumWithGst(cart.items)) : undefined}>
                <Button type="submit" size="lg" variant="cart" className="bar-button" loading={busy}>{busy ? "Calculating…" : editing ? "Save and continue" : "Continue to review"}</Button>
                <Link href="/cart" className="hidden min-h-11 items-center font-semibold text-primary underline underline-offset-4 wide:inline-flex">Back to cart</Link>
              </ActionBar>
            </form>
          )}

          {step === "review" && (
            <>
              {title("Check your order", "Nothing is charged yet. You pay on the next step.")}
              <div ref={problem} className="space-y-4 empty:hidden">
                {error && <Alert>{error}</Alert>}
                {changes.length > 0 && (
                  <Alert tone="warning">
                    <p className="font-semibold">Something changed while you were shopping</p>
                    <ul className="mt-1 space-y-1">{changes.map((text) => <li key={text}>{text}</li>)}</ul>
                    <p className="mt-1">The new total is <strong>{total}</strong>.</p>
                  </Alert>
                )}
              </div>
              {delivery && (
                <section className={cn(CARD, "flex items-center gap-5")}>
                  <icons.delivery size={24} className="size-9 shrink-0 text-primary" aria-hidden="true" />
                  <div>
                    <p className="text-muted-foreground">Expected delivery</p>
                    <h2 className="text-2xl font-bold tracking-tight">By {delivery}</h2>
                    <p className="text-muted-foreground">{isPrinted(lines) ? "We print your items first, then the courier brings them." : "This is an estimate and can change."}</p>
                  </div>
                </section>
              )}
              <section className="checkout-card px-4 py-1 sm:px-6">
                <Info icon={icons.location} title="Deliver to" action={changeButton("delivery address")}><AddressText address={address} /></Info>
                <Info icon={icons.mail} title="Contact" action={changeButton("contact details")}>
                  <p>{email}</p>
                  <p className="text-muted-foreground">{address.phone}</p>
                </Info>
              </section>
              <div className={cn(CARD, "py-2 sm:py-3")}>
                <Checkbox
                  checked={accepted} aria-invalid={notAccepted || undefined} aria-describedby={notAccepted ? "accept-problem" : undefined}
                  onChange={(e) => { setAccepted(e.target.checked); setNotAccepted(false); }}
                >
                  I am 18 or older, and I accept the <PolicyLink href="/legal/terms">Terms &amp; Conditions</PolicyLink> and the <PolicyLink href="/legal/returns">Returns &amp; Refunds Policy</PolicyLink>.
                </Checkbox>
                {notAccepted && <p id="accept-problem" role="alert" className="pb-2 text-sm font-semibold text-danger">Tick the box to place the order.</p>}
              </div>
              <ActionBar label="Total" total={total ?? undefined}>
                <Button size="lg" variant="cart" className="bar-button" loading={busy} onClick={placeOrder}>
                  {busy ? "Placing the order…" : changes.length ? "Accept new total and pay" : "Place order and pay"}
                </Button>
              </ActionBar>
            </>
          )}

          {step === "payment" && confirmed && (
            <>
              {title(waiting ? "Checking your payment" : `Pay ${total}`, (
                <>Order <span className="break-all font-mono font-semibold text-foreground">{confirmed.order.order_number}</span> is saved. We start on it as soon as you pay.</>
              ))}
              <PaymentCheckout
                choose payment={confirmed.payment} onWaiting={setWaiting} onPaid={() => setPaid(true)}
                customer={{ name: address.recipient_name, email, contact: address.phone }}
              />
              {/* Without the paid page, this code is the only way back to the order. */}
              {!signedIn && confirmed.order.lookup_token && (waiting || !confirmed.payment.checkout_key) && <GuestCode code={confirmed.order.lookup_token} />}
            </>
          )}
        </div>

        <OrderSummary lines={lines} subtotal={cart ? sumWithGst(cart.items).toFixed(2) : "0"} totals={totals} totalLabel={order ? "To pay" : session ? "Total" : "Before delivery"}>
          {!order && (
            <CouponBox key={step} applied={session?.coupon_code ?? ""} code={couponCode} onCode={setCouponCode} onApply={applyCoupon} checksLater={!session} />
          )}
        </OrderSummary>
      </div>
    </div>
  );
}

/** In a new tab, so that the checkout stays as it is. */
function PolicyLink({ href, children }: { href: string; children: React.ReactNode }) {
  return <a href={href} target="_blank" rel="noopener" className="font-semibold text-primary underline underline-offset-4">{children}<span className="sr-only"> (opens a new tab)</span></a>;
}
