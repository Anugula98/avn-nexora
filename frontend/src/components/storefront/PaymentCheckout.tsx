"use client";

import { useEffect, useId, useRef, useState } from "react";
import { ActionBar } from "@/components/checkout/ActionBar";
import { Choice } from "@/components/checkout/Choice";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { formatPrice } from "@/lib/price";
import { apiRequest, type ApiPath } from "@/services/api";

export const FAKE_E2E_CHECKOUT_KEY = "fake_e2e";

export interface CheckoutPayment {
  provider_order_id: string;
  amount_paise: number;
  currency: string;
  checkout_key?: string;
  status?: string;
}

interface PaymentProof {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
}

export interface PayingCustomer {
  name: string;
  email: string;
  contact: string;
}

/** Razorpay's names for the ways to pay. */
const METHODS = [
  { id: "upi", title: "UPI", text: "Any UPI app", icon: icons.upi, by: "UPI" },
  { id: "card", title: "Card", text: "Debit or credit card", icon: icons.payment, by: "card" },
  { id: "netbanking", title: "Net banking", text: "Your bank’s website", icon: icons.bank, by: "net banking" },
  { id: "wallet", title: "Wallet", text: "Money in a wallet app", icon: icons.wallet, by: "wallet" },
] as const;

type Razorpay = new (options: {
  key: string;
  order_id: string;
  amount: number;
  currency: string;
  name: string;
  handler: (proof: PaymentProof) => void;
  modal: { ondismiss: () => void };
  prefill?: Partial<PayingCustomer> & { method?: string };
}) => { open: () => void; on?: (event: "payment.failed", listener: () => void) => void };

type RazorpayWindow = Window & { Razorpay?: Razorpay };
let checkoutScript: Promise<Razorpay> | undefined;

function loadRazorpay(): Promise<Razorpay> {
  const browser = window as RazorpayWindow;
  if (browser.Razorpay) return Promise.resolve(browser.Razorpay);
  checkoutScript ??= new Promise<Razorpay>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.async = true;
    const timer = setTimeout(() => fail(), 12_000);
    function fail() {
      clearTimeout(timer);
      script.remove();
      checkoutScript = undefined;
      reject(new Error("The payment window could not load. Try again."));
    }
    script.onload = () => {
      clearTimeout(timer);
      if (browser.Razorpay) resolve(browser.Razorpay);
      else fail();
    };
    script.onerror = fail;
    document.head.append(script);
  });
  return checkoutScript;
}

/**
 * `onPaid` runs once the backend has confirmed the payment. With `choose`, as in the checkout, the
 * customer first picks how to pay and `onWaiting` says when a payment is being checked.
 */
export function PaymentCheckout({ payment, onPaid, onWaiting, customer, choose = false, startNow = false }: {
  payment: CheckoutPayment;
  onPaid?: () => void;
  onWaiting?: (waiting: boolean) => void;
  /** Filled in for the customer in the payment window. */
  customer?: PayingCustomer;
  choose?: boolean;
  /** Opens the payment window at once: the customer has just pressed a button to pay. */
  startNow?: boolean;
}) {
  const [busy, setBusy] = useState(false);
  const [paid, setPaid] = useState(payment.status === "captured");
  const [proof, setProof] = useState<PaymentProof | null>(null);
  const [message, setMessage] = useState("");
  const [method, setMethod] = useState<(typeof METHODS)[number]>(METHODS[0]);
  const [failed, setFailed] = useState(false);
  const group = useId();
  const started = useRef(false);

  useEffect(() => {
    if (!startNow || started.current || payment.checkout_key === FAKE_E2E_CHECKOUT_KEY) return;
    started.current = true;
    void pay();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only once, when it appears
  }, []);

  async function verify(result: PaymentProof) {
    setBusy(true);
    setMessage("");
    setFailed(false);
    setProof(result);
    onWaiting?.(true);
    try {
      if (result.razorpay_order_id !== payment.provider_order_id) throw new Error("Unexpected payment order.");
      const confirmed = await apiRequest<{ status: string }>("/payments/verify/", {
        method: "POST",
        body: JSON.stringify({
          provider_order_id: payment.provider_order_id,
          provider_payment_id: result.razorpay_payment_id,
          signature: result.razorpay_signature,
        }),
      });
      if (confirmed.status !== "captured") throw new Error(choose ? "" : "Payment is processing.");
      setPaid(true);
      onPaid?.();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Payment confirmation is pending.");
    } finally {
      setBusy(false);
    }
  }

  async function pay() {
    if (!payment.checkout_key) return;
    setBusy(true);
    setMessage("");
    setFailed(false);
    try {
      const Checkout = await loadRazorpay();
      const checkout = new Checkout({
        key: payment.checkout_key,
        order_id: payment.provider_order_id,
        amount: payment.amount_paise,
        currency: payment.currency,
        name: "AVN Nexora",
        handler: (result) => { void verify(result); },
        modal: { ondismiss: () => {
          setBusy(false);
        } },
        ...(customer && { prefill: { ...customer, ...(choose && { method: method.id }) } }),
      });
      checkout.on?.("payment.failed", () => setFailed(true));
      checkout.open();
    } catch (error) {
      setBusy(false);
      setMessage(error instanceof Error ? error.message : "The payment window could not open.");
    }
  }

  // End-to-end stack only: the backend sends this key solely under config.settings.e2e.
  async function simulate(outcome: "success" | "failure") {
    setBusy(true);
    setMessage("");
    try {
      const result = await apiRequest<{ provider_order_id: string; provider_payment_id: string; signature: string }>(
        // Not in the OpenAPI schema on purpose: the route exists only in the e2e stack.
        "/payments/e2e/simulate/" as ApiPath,
        { method: "POST", body: JSON.stringify({ provider_order_id: payment.provider_order_id, outcome }) }
      );
      if (outcome === "failure") {
        setMessage("Payment failed. You have not been charged. Try again.");
        setBusy(false);
        return;
      }
      await verify({
        razorpay_order_id: result.provider_order_id,
        razorpay_payment_id: result.provider_payment_id,
        razorpay_signature: result.signature,
      });
    } catch (error) {
      setBusy(false);
      setMessage(error instanceof Error ? error.message : "The test payment could not run.");
    }
  }

  if (paid) return <Alert tone="success"><p className="font-semibold">Payment confirmed.</p></Alert>;
  if (!payment.checkout_key) return <p className="text-muted-foreground">Online payment is unavailable for this order.</p>;
  if (payment.checkout_key === FAKE_E2E_CHECKOUT_KEY) {
    return (
      <div className="space-y-3 rounded-md border border-dashed border-input p-4">
        <p className="text-sm font-semibold">Test payment (demo stack, no money moves)</p>
        {message && <Alert>{message}</Alert>}
        <div className="flex flex-wrap gap-3">
          <Button loading={busy} onClick={() => void simulate("success")}>
            {busy ? "Checking payment…" : "Simulate successful payment"}
          </Button>
          <Button variant="outline" disabled={busy} onClick={() => void simulate("failure")}>
            Simulate failed payment
          </Button>
        </div>
      </div>
    );
  }
  const failure = failed && (
    <Alert>
      <p className="font-semibold">The payment did not go through</p>
      <p>Your order is still saved. Try again{choose && ", or choose another way to pay"}.</p>
    </Alert>
  );
  if (choose) {
    return (
      <div className="space-y-6">
        {failure}
        {proof ? (
          <Alert tone="warning">
            <p className="font-semibold">We are waiting for the bank to confirm</p>
            <p>Please do not pay again. This usually takes less than a minute.{message && ` ${message}`}</p>
          </Alert>
        ) : (
          <>
            {message && <Alert>{message}</Alert>}
            <fieldset className="checkout-card p-4 sm:p-6">
              <legend className="float-left mb-4 w-full font-display text-xl font-bold">How would you like to pay?</legend>
              <div className="clear-both grid gap-3 sm:grid-cols-2 sm:gap-4">
                {METHODS.map((item) => (
                  <Choice key={item.id} name={group} title={item.title} text={item.text} icon={item.icon} checked={method.id === item.id} onPick={() => setMethod(item)} />
                ))}
              </div>
              <p className="mt-4 flex items-start gap-3 text-sm text-muted-foreground">
                <icons.securePayment size={20} className="shrink-0 text-primary" aria-hidden="true" />
                You finish in Razorpay’s secure window. Your card number and UPI PIN go to them, never to us.
              </p>
            </fieldset>
            <p className="flex items-start gap-3 px-1 text-sm text-muted-foreground">
              <icons.clock size={20} className="shrink-0 text-primary" aria-hidden="true" />
              We keep your order for 30 minutes. After that an unpaid order is cancelled.
            </p>
          </>
        )}
        <ActionBar label="To pay" total={formatPrice(payment.amount_paise / 100)}>
          <Button size="lg" variant="cart" className="bar-button" loading={busy} onClick={() => proof ? void verify(proof) : void pay()}>
            {busy ? "Checking payment…" : proof ? "Check payment status" : failed ? `Try again with ${method.by}` : `Pay by ${method.by}`}
          </Button>
        </ActionBar>
      </div>
    );
  }
  return (
    <div className="space-y-3">
      {failure}
      {message && <Alert>{message}</Alert>}
      <Button size="lg" className="w-full" loading={busy} onClick={() => proof ? void verify(proof) : void pay()}>
        {!busy && !proof && <icons.securePayment size={20} aria-hidden="true" />}
        {busy ? "Checking payment…" : proof ? "Check payment status" : "Pay securely"}
      </Button>
    </div>
  );
}
