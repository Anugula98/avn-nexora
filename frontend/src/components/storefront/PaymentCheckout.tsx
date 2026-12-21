"use client";

import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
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

type Razorpay = new (options: {
  key: string;
  order_id: string;
  amount: number;
  currency: string;
  name: string;
  handler: (proof: PaymentProof) => void;
  modal: { ondismiss: () => void };
}) => { open: () => void };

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

/** `onPaid` runs once the backend has confirmed the payment. */
export function PaymentCheckout({ payment, onPaid }: { payment: CheckoutPayment; onPaid?: () => void }) {
  const [busy, setBusy] = useState(false);
  const [paid, setPaid] = useState(payment.status === "captured");
  const [proof, setProof] = useState<PaymentProof | null>(null);
  const [message, setMessage] = useState("");

  async function verify(result: PaymentProof) {
    setBusy(true);
    setMessage("");
    setProof(result);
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
      if (confirmed.status !== "captured") throw new Error("Payment is processing.");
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
    try {
      const Checkout = await loadRazorpay();
      new Checkout({
        key: payment.checkout_key,
        order_id: payment.provider_order_id,
        amount: payment.amount_paise,
        currency: payment.currency,
        name: "AVN Nexora",
        handler: (result) => { void verify(result); },
        modal: { ondismiss: () => {
          setBusy(false);
        } },
      }).open();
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
  return (
    <div className="space-y-3">
      {message && <Alert>{message}</Alert>}
      <Button size="lg" className="w-full" loading={busy} onClick={() => proof ? void verify(proof) : void pay()}>
        {!busy && !proof && <icons.securePayment size={20} aria-hidden="true" />}
        {busy ? "Checking payment…" : proof ? "Check payment status" : "Pay securely"}
      </Button>
    </div>
  );
}
