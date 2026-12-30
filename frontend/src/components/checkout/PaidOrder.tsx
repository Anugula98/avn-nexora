"use client";

import { useState, type ReactNode } from "react";
import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";
import { icons, type LucideIcon } from "@/components/ui/icons";
import { formatLongDate } from "@/lib/date";
import { formatPrice } from "@/lib/price";
import { SIGNUP_EMAIL_KEY } from "@/services/auth";
import type { ConfirmedCheckout } from "@/services/responses";
import { OrderProgress } from "@/components/orders/OrderProgress";
import { fromOrder, Lines } from "./lines";
import { TotalLine, TotalRows } from "./OrderSummary";

type Order = ConfirmedCheckout["order"];

/** One fact about the delivery, with its icon. */
export function Info({ icon: Icon, title, children, action }: { icon: LucideIcon; title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex items-start gap-4 border-border py-4 [&+&]:border-t">
      <Icon size={20} className="mt-0.5 shrink-0 text-primary" aria-hidden="true" />
      <div className="min-w-0 flex-1 break-words">
        <p className="font-semibold">{title}</p>
        {children}
      </div>
      {action}
    </div>
  );
}

/** The code with which a customer without an account finds the order again. */
export function GuestCode({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <section className="checkout-card space-y-3 p-4 sm:p-6">
      <h2 className="text-xl font-bold">Keep your tracking code</h2>
      <p className="text-muted-foreground">Without an account, you need this code and your email address to open the order later.</p>
      <div className="flex items-center justify-between gap-3 rounded-md border border-input bg-field py-1 pl-4 pr-1">
        <code className="min-w-0 select-all break-all">{code}</code>
        <Button
          variant="ghost" size="sm" className="shrink-0 text-primary"
          onClick={() => { navigator.clipboard?.writeText(code).then(() => setCopied(true), () => undefined); }}
        >
          <span aria-live="polite">{copied ? "Copied" : "Copy"}</span><span className="sr-only"> tracking code</span>
        </Button>
      </div>
    </section>
  );
}

/**
 * The order was sent with the answer to "Place order", before the payment. The shop has confirmed the
 * payment since, so the progress shows it like the order page does.
 */
const asPaid = (order: Order, paidAt: string): Order => ({
  ...order, status: "paid", status_history: [...order.status_history, { to_status: "paid", created_at: paidAt }],
});

/** The page after a confirmed payment. */
export function PaidOrder({ order, signedIn, heading }: { order: Order; signedIn: boolean; heading: React.Ref<HTMLHeadingElement> }) {
  const [paidAt] = useState(() => new Date().toISOString());
  const lines = order.lines.map(fromOrder);
  const address = order.shipping_address;
  const delivery = formatLongDate(order.expected_delivery_date);
  const card = "checkout-card space-y-4 p-4 sm:p-6";
  return (
    <div className="space-y-6">
      <div className="pb-2 pt-4 text-center">
        <span className="mx-auto mb-5 grid size-16 place-items-center rounded-full bg-success text-success-foreground"><icons.check size={24} strokeWidth={2.6} className="size-9" aria-hidden="true" /></span>
        <h1 ref={heading} tabIndex={-1} className="text-balance text-3xl font-bold tracking-tight outline-none md:text-4xl">
          {address ? `Thank you, ${address.recipient_name.split(" ")[0]}. ` : "Thank you. "}Your order is paid.
        </h1>
        <p className="mt-2 text-muted-foreground">
          Order <span className="break-all font-mono font-semibold text-foreground">{order.order_number}</span>. We email the confirmation to {order.customer_email}.
        </p>
      </div>

      <section className={card}>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-muted-foreground">Expected delivery</p>
            <h2 className="text-2xl font-bold tracking-tight md:text-3xl">{delivery ? `By ${delivery}` : "The date follows"}</h2>
          </div>
          <div className="flex w-full flex-wrap gap-3 wide:w-auto [&>*]:flex-1 [&>*]:whitespace-nowrap">
            {signedIn
              ? <Link href={`/orders/${encodeURIComponent(order.order_number)}`} className={buttonVariants({ variant: "cart", size: "lg" })}>View your order</Link>
              : <Link href={`/tracking?order=${encodeURIComponent(order.order_number)}`} className={buttonVariants({ variant: "cart", size: "lg" })}>Track this order</Link>}
            <Link href="/shop" className={buttonVariants({ variant: "outline", size: "lg" })}>Continue shopping</Link>
          </div>
        </div>
        <OrderProgress order={asPaid(order, paidAt)} />
      </section>

      {!signedIn && (
        <div className="grid gap-6 wide:grid-cols-2">
          {order.lookup_token && <GuestCode code={order.lookup_token} />}
          <section className={card}>
            <h2 className="text-xl font-bold">Save it to an account</h2>
            <p className="text-muted-foreground">
              Use {order.customer_email} and confirm it: this order then appears under your orders, without the code.
            </p>
            <Link
              href="/register" className={buttonVariants({ variant: "outline" })}
              onClick={() => { try { sessionStorage.setItem(SIGNUP_EMAIL_KEY, order.customer_email); } catch { /* private mode */ } }}
            >
              Create an account
            </Link>
          </section>
        </div>
      )}

      <div className="grid items-start gap-6 wide:grid-cols-2">
        <section className={card}>
          <h2 className="text-xl font-bold">What you ordered</h2>
          <Lines lines={lines} />
          <TotalRows subtotal={order.subtotal_inr} totals={order} />
          <TotalLine label="Paid" value={formatPrice(order.total_inr)} />
        </section>
        <section className={card}>
          <h2 className="text-xl font-bold">Details</h2>
          <div className="-my-4">
            {address && <Info icon={icons.location} title="Deliver to"><AddressText address={address} /></Info>}
            <Info icon={icons.mail} title="Contact">
              <p>{order.customer_email}</p>
              {address && <p className="text-muted-foreground">{address.phone}</p>}
            </Info>
          </div>
          <p className="text-muted-foreground">
            Is something wrong? Tell us soon: <Link href="/support" className="font-semibold text-primary underline underline-offset-4">contact support</Link>.
          </p>
        </section>
      </div>
    </div>
  );
}

export function AddressText({ address }: { address: NonNullable<Order["shipping_address"]> }) {
  return (
    <>
      <p>{address.recipient_name}</p>
      <p className="text-muted-foreground">
        {[address.line1, address.line2, address.city, `${address.state} ${address.pin_code}`].filter(Boolean).join(", ")}
      </p>
    </>
  );
}
