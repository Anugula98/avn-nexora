"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ReturnRequestForm } from "@/components/storefront/ReturnRequestForm";
import { SoldBy } from "@/components/storefront/SoldBy";
import { Alert } from "@/components/ui/alert";
import { StatusBadge, statusLabel } from "@/components/ui/badge";
import { Breadcrumb } from "@/components/ui/breadcrumb";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { icons } from "@/components/ui/icons";
import { Loading, Skeleton, SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { usePolling } from "@/hooks/usePolling";
import { formatDate, formatDateTime } from "@/lib/date";
import { canCancel, countItems, isFinished, ORDER_POLL_MS, orderSteps } from "@/lib/orders";
import { formatPrice } from "@/lib/price";
import { ApiError, apiRequest } from "@/services/api";
import type { CustomerOrder, TrackingResult } from "@/services/responses";
import { ItemPicture } from "./ItemPicture";
import { LiveNote } from "./LiveNote";
import { OrderSteps } from "./OrderSteps";

type Shipment = NonNullable<TrackingResult["shipment"]>;

/** One order of the signed-in customer. Guests use the tracking page. */
export function OrderDetails({ number }: { number: string }) {
  const path = `/orders/${encodeURIComponent(number)}/` as const;
  const [order, setOrder] = useState<CustomerOrder | null>(null);
  const [shipment, setShipment] = useState<Shipment | null>(null);
  const [problem, setProblem] = useState<"missing" | "failed" | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [cancelling, setCancelling] = useState(false);
  const question = useRef<HTMLDialogElement>(null);

  const load = useCallback((signal?: AbortSignal) => Promise.all([
    apiRequest<CustomerOrder>(path, { signal, cache: "no-store" }),
    // The order is worth showing without the courier's updates.
    apiRequest<TrackingResult>(`${path}tracking/`, { signal, cache: "no-store" }).catch(() => null),
  ]).then(([latest, tracking]) => {
    if (signal?.aborted) return;
    setOrder(latest);
    if (tracking) setShipment(tracking.shipment);
    setProblem(null);
  }), [path]);

  const fail = (failure: unknown) => setProblem(failure instanceof ApiError && [401, 403, 404].includes(failure.status) ? "missing" : "failed");
  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal).catch((failure) => { if (!controller.signal.aborted) fail(failure); });
    return () => controller.abort();
  }, [load]);

  const live = !!order && !isFinished(order);
  usePolling(load, live, false, ORDER_POLL_MS);

  async function cancel() {
    if (!order) return;
    setCancelling(true);
    setError("");
    setNotice("");
    try {
      await apiRequest(`${path}cancel/`, { method: "POST" });
      setNotice(order.status === "pending_payment"
        ? `Order ${order.order_number} is cancelled.`
        : `Order ${order.order_number} is cancelled. ${formatPrice(order.total_inr)} will be refunded to the payment method you used.`);
      await load().catch(() => setOrder({ ...order, status: "cancelled" }));
    } catch (failure) {
      setError(failure instanceof ApiError ? failure.message : "Could not cancel order.");
    } finally {
      setCancelling(false);
      question.current?.close();
    }
  }

  const way = [{ label: "Account", href: "/account" }, { label: "My Orders", href: "/orders" }, { label: number }];
  if (!order) {
    return (
      <div className="space-y-6 py-4">
        <Breadcrumb items={way} />
        {problem === "missing" ? (
          <EmptyState icon={icons.orders} title="This order was not found" heading="h1" text="Sign in with the account you ordered with. If you ordered as a guest, track the order with your email address and tracking code.">
            <Link href="/login" className={buttonVariants()}>Sign in</Link>
            <Link href={`/tracking?order=${encodeURIComponent(number)}`} className={buttonVariants({ variant: "outline" })}>Track order</Link>
          </EmptyState>
        ) : problem ? <ErrorState title="Your order could not be loaded" heading="h1" onRetry={() => void load().catch(fail)} />
          : <Loading label="Loading order…" className="space-y-6"><Skeleton className="h-24" /><SkeletonRows /></Loading>}
      </div>
    );
  }

  const items = countItems(order);
  const address = order.shipping_address;
  const saved = Number(order.discount_inr);
  return (
    <div className="space-y-8 py-4">
      <div className="space-y-4">
        <Breadcrumb items={way} />
        <div className="flex flex-wrap items-center gap-x-8 gap-y-4 rounded-lg border border-border bg-surface p-4 sm:p-6">
          <div className="min-w-0">
            <h1 className="text-xl font-bold sm:text-2xl">Order <span className="inline-block break-all">{order.order_number}</span></h1>
            <p className="text-muted-foreground">{items} {items === 1 ? "item" : "items"}</p>
          </div>
          <div className="sm:border-l sm:border-input sm:pl-8">
            <p className="font-display text-xl font-bold tabular-nums">{formatPrice(order.total_inr)}</p>
            {saved > 0 && <p className="font-semibold text-success">You saved {formatPrice(saved)}</p>}
          </div>
          {formatDate(order.created_at) && (
            <p className="text-muted-foreground sm:border-l sm:border-input sm:pl-8"><time dateTime={order.created_at}>{formatDate(order.created_at)}</time></p>
          )}
          <span aria-live="polite" className="sm:ml-auto"><StatusBadge status={order.status} /></span>
        </div>
        {error && <Alert>{error}</Alert>}
        {notice && <Alert tone="success">{notice}</Alert>}
      </div>

      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <section aria-labelledby="order-items" className="min-w-0 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
            <h2 id="order-items" className="text-xl font-bold">Items and delivery</h2>
            {live && <LiveNote />}
          </div>
          <OrderSteps steps={orderSteps(order)} />
          {shipment && <ShipmentBox shipment={shipment} />}

          <div className="rounded-lg border border-border bg-surface">
            <ul aria-label="Items in this order" className="divide-y divide-border px-4 sm:px-6">
              {order.lines.map((line) => (
                <li key={line.id} className="flex gap-4 py-4 sm:py-6">
                  <ItemPicture line={line} />
                  <div className="min-w-0 space-y-1">
                    <p className="break-words font-semibold">
                      {line.product_slug ? <Link href={`/products/${encodeURIComponent(line.product_slug)}`} className="hover:text-primary hover:underline">{line.name}</Link> : line.name}
                    </p>
                    <p className="text-sm text-muted-foreground">{line.variant_title && `${line.variant_title} · `}Qty {line.quantity}</p>
                    <p className="font-display font-bold tabular-nums">{formatPrice(line.line_total_inr)}</p>
                  </div>
                </li>
              ))}
            </ul>
            {canCancel(order) && (
              <div className="border-t border-border p-2 text-center">
                <Button variant="ghost" className="w-full text-danger" onClick={() => question.current?.showModal()}>Cancel Order</Button>
              </div>
            )}
            {order.status === "delivered" && order.lines.length > 0 && (
              <div className="border-t border-border px-4 py-2 sm:px-6"><ReturnRequestForm order={order.id} lines={order.lines} /></div>
            )}
          </div>
          <SoldBy seller={order.seller} />
        </section>

        <div className="space-y-8">
          {address && (
            <section aria-labelledby="order-address" className="space-y-4">
              <h2 id="order-address" className="text-xl font-bold">Delivery address</h2>
              <Card>
                <address className="break-words not-italic">
                  <span className="block font-semibold">{address.recipient_name}</span>
                  <span className="block">{address.line1}</span>
                  {address.line2 && <span className="block">{address.line2}</span>}
                  <span className="block">{address.city}, {address.state} {address.pin_code}</span>
                  <span className="mt-2 block text-muted-foreground">Phone {address.phone}</span>
                </address>
              </Card>
            </section>
          )}
          <section aria-labelledby="order-payment" className="space-y-4">
            <h2 id="order-payment" className="text-xl font-bold">Payment details</h2>
            <Card>
              <dl className="space-y-3">
                {order.lines.map((line) => <Amount key={line.id} label={line.name} note={line.quantity > 1 ? ` × ${line.quantity}` : ""} value={line.line_total_inr} />)}
                {saved > 0 && <Amount label="Discount" value={saved} minus />}
                {Number(order.tax_inr) > 0 && <Amount label="GST" value={order.tax_inr} />}
                <Amount label="Shipping" value={order.shipping_inr} />
                <div className="flex items-baseline justify-between gap-4 border-t border-dashed border-input pt-4">
                  <dt className="text-lg font-bold">Total</dt>
                  <dd className="font-display text-2xl font-bold tabular-nums">{formatPrice(order.total_inr)}</dd>
                </div>
              </dl>
            </Card>
          </section>
          <Link href="/support" className={buttonVariants({ variant: "outline", className: "w-full" })}>
            <icons.support size={16} aria-hidden="true" /> Get help with this order
          </Link>
        </div>
      </div>

      <Modal ref={question} title="Cancel this order?">
        <p className="text-muted-foreground">
          The whole order will be cancelled. You cannot undo this.
          {order.status !== "pending_payment" && ` ${formatPrice(order.total_inr)} will be refunded to the payment method you used.`}
        </p>
        <div className="mt-6 flex flex-wrap justify-end gap-3">
          <Button variant="outline" onClick={() => question.current?.close()}>Keep the order</Button>
          <Button variant="destructive" loading={cancelling} onClick={() => void cancel()}>{cancelling ? "Cancelling…" : "Yes, cancel it"}</Button>
        </div>
      </Modal>
    </div>
  );
}

function Amount({ label, note, value, minus = false }: { label: string; note?: string; value: string | number; minus?: boolean }) {
  return (
    <div className={minus ? "flex justify-between gap-4 font-semibold text-success" : "flex justify-between gap-4"}>
      <dt className="min-w-0 break-words">{label}{note}</dt>
      <dd className="shrink-0 tabular-nums">{minus && "-"}{formatPrice(value)}</dd>
    </div>
  );
}

/** The parcel: the courier, its number, and what the courier reported, the newest first. */
function ShipmentBox({ shipment }: { shipment: Shipment }) {
  const events = [...shipment.events].reverse();
  return (
    <Card>
      <div className="flex items-center gap-4">
        <span className="grid size-11 shrink-0 place-items-center rounded-md bg-muted text-primary"><icons.delivery size={20} aria-hidden="true" /></span>
        <div className="min-w-0">
          <p className="font-semibold">Parcel: {statusLabel(shipment.status).toLowerCase()}</p>
          {shipment.awb_number && <p className="break-words text-sm text-muted-foreground">{shipment.courier} · Tracking number {shipment.awb_number}</p>}
        </div>
      </div>
      {events.length > 0 && (
        <ol aria-label="Delivery updates" className="mt-4 max-h-80 space-y-4 overflow-y-auto border-t border-border pt-4 text-sm" tabIndex={0}>
          {events.map((event, index) => (
            <li key={events.length - index}>
              <p className="font-semibold">{event.courier_status}</p>
              {(event.description || event.location) && <p className="text-muted-foreground">{event.description || event.location}</p>}
              <time dateTime={event.occurred_at} className="text-muted-foreground">{formatDateTime(event.occurred_at)}</time>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}
