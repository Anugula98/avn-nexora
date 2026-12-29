"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { SignInLink } from "@/components/account/SignInLink";
import { useRouter } from "next/navigation";
import { Alert } from "@/components/ui/alert";
import { StatusBadge, statusLabel } from "@/components/ui/badge";
import { courierUpdate } from "@/lib/courierUpdate";
import { Breadcrumb } from "@/components/ui/breadcrumb";
import { Button, buttonVariants } from "@/components/ui/button";
import { Modal } from "@/components/ui/dialog";
import { icons } from "@/components/ui/icons";
import { Loading, Skeleton, SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { ReturnRequestForm } from "@/components/storefront/ReturnRequestForm";
import { SoldBy } from "@/components/storefront/SoldBy";
import { usePolling } from "@/hooks/usePolling";
import { ACCOUNT_POLL_MS, canCancel, countItems, isFinished, orderSteps } from "@/lib/accountRecords";
import { formatDate, formatDateTime } from "@/lib/date";
import { formatPrice } from "@/lib/price";
import { cn } from "@/lib/utils";
import { ApiError, apiRequest, resolvePublicBackendUrl } from "@/services/api";
import { addToCart } from "@/services/catalog";
import type { CustomerInvoice, CustomerOrder, CustomerOrderDetail, TrackingResult } from "@/services/responses";
import { ItemPicture } from "./ItemPicture";
import { PayNow } from "./PayNow";

type Shipment = NonNullable<TrackingResult["shipment"]>;

const CARD = "rounded-xl border border-slate-800/80 bg-[#151E2B]";

/** The way of an order that is not cancelled or sent back. */
const STAGES = ["pending_payment", "paid", "processing", "shipped", "delivered"];

/** Only these orders are still to be delivered; a cancelled or returned one has no delivery date. */
const isOnItsWay = (order: { status: string }) => STAGES.slice(0, -1).includes(order.status);

/** Five-stage customer stepper mapped cleanly from backend order statuses. */
interface StepNode {
  label: string;
  at: string;
  expected?: string;
  subtext?: string;
  state: "done" | "current" | "upcoming" | "stopped";
}

function buildOrderStepper(order: CustomerOrder): StepNode[] {
  const when = (status: string) =>
    status === "pending_payment"
      ? order.created_at
      : order.status_history.findLast((e) => e.to_status === status)?.created_at ?? "";

  const shortExpected = order.expected_delivery_date ? formatDate(order.expected_delivery_date) : "";

  // Cancelled, returned or refunded: the steps it made, and none to come.
  if (!STAGES.includes(order.status)) {
    return orderSteps(order).map(({ label, at, state }) => ({ label, at, state: state === "next" ? "upcoming" : state }));
  }

  const currentIdx = STAGES.indexOf(order.status);

  const defs = [
    { key: "pending_payment", label: "Order placed", subtext: "Order received" },
    { key: "paid", label: "Payment confirmed", subtext: "Payment verified" },
    { key: "processing", label: "Packed & Processed", subtext: "Ready for courier" },
    { key: "shipped", label: "Shipped", subtext: "In transit" },
    { key: "delivered", label: "Delivered", subtext: "Delivered" },
  ];

  return defs.map((def, i) => {
    const at = when(def.key);
    if (i < currentIdx || (order.status === "delivered" && i === currentIdx)) {
      return { label: def.label, at, state: "done" };
    }
    if (i === currentIdx) {
      return { label: def.label, at: at || order.created_at, subtext: def.subtext, state: "current" };
    }
    return {
      label: def.label,
      at: "",
      expected: def.key === "delivered" && shortExpected ? `Expected: ${shortExpected}` : undefined,
      state: "upcoming",
    };
  });
}

function stageName(status: string): string {
  switch (status) {
    case "pending_payment": return "Awaiting Payment";
    case "paid": return "Payment Confirmed";
    case "processing": return "Processing & Packed";
    case "shipped": return "In Transit";
    case "delivered": return "Delivered";
    case "cancelled": return "Cancelled";
    default: return statusLabel(status);
  }
}

const DELHIVERY_TRACK_URL = (
  process.env.NEXT_PUBLIC_DELHIVERY_TRACK_URL || "https://www.delhivery.com/track-v2/package/"
).replace(/\/?$/, "/");
const SHIPROCKET_TRACK_URL = (
  process.env.NEXT_PUBLIC_SHIPROCKET_TRACK_URL || "https://shiprocket.co/tracking/"
).replace(/\/?$/, "/");

/** The courier's own page for a parcel; empty for a courier whose address we do not know. */
function courierTrackingUrl(courier: string, awb: string): string {
  const name = courier.toLowerCase();
  const base = name.includes("shiprocket") ? SHIPROCKET_TRACK_URL : name.includes("delhivery") ? DELHIVERY_TRACK_URL : "";
  return base && awb ? `${base}${encodeURIComponent(awb)}` : "";
}

/** One order of the signed-in customer. Guests use the tracking page. */
export function OrderDetails({ number }: { number: string }) {
  const path = `/orders/${encodeURIComponent(number)}/` as const;
  const [order, setOrder] = useState<CustomerOrderDetail | null>(null);
  const [shipment, setShipment] = useState<Shipment | null>(null);
  const [problem, setProblem] = useState<"missing" | "failed" | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [cancelling, setCancelling] = useState(false);
  const [downloadingInvoice, setDownloadingInvoice] = useState(false);
  const [invoiceError, setInvoiceError] = useState("");
  const [reordering, setReordering] = useState(false);
  const [reorderError, setReorderError] = useState("");
  const router = useRouter();
  const question = useRef<HTMLDialogElement>(null);

  const load = useCallback((signal?: AbortSignal) => Promise.all([
    apiRequest<CustomerOrderDetail>(path, { signal, cache: "no-store" }),
    // The order is worth showing without the courier's updates.
    apiRequest<TrackingResult>(`${path}tracking/`, { signal, cache: "no-store" }).catch(() => null),
  ]).then(([latest, tracking]) => {
    if (signal?.aborted) return;
    const mergedOrder = tracking?.expected_delivery_date && !latest.expected_delivery_date
      ? { ...latest, expected_delivery_date: tracking.expected_delivery_date, estimated_days: tracking.estimated_days }
      : latest;
    setOrder(mergedOrder);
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
  usePolling(load, live, false, ACCOUNT_POLL_MS);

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

  /** Puts the order's catalogue items back in the cart; custom prints need a new quote. */
  async function orderAgain() {
    if (!order) return;
    setReordering(true);
    setReorderError("");
    const missed: string[] = [];
    for (const line of order.lines) {
      if (line.variant_id === null) { missed.push(line.name); continue; }
      try {
        await addToCart(line.variant_id, line.quantity, line.personal_text || undefined);
      } catch {
        missed.push(line.name);
      }
    }
    setReordering(false);
    const added = order.lines.length - missed.length;
    if (added === 0) {
      setReorderError("None of these items can be ordered again right now.");
      return;
    }
    if (missed.length) {
      setReorderError(`Not added: ${missed.join(", ")} (no longer available, or a custom print). The rest is in your cart.`);
      return;
    }
    router.push("/cart");
  }

  async function downloadInvoice() {
    if (!order) return;
    setDownloadingInvoice(true);
    setInvoiceError("");
    try {
      const list = await apiRequest<CustomerInvoice[] | { results: CustomerInvoice[] }>("/invoices/", { cache: "no-store" });
      const items = Array.isArray(list) ? list : list.results ?? [];
      const match = items.find((inv) => inv.order_number === order.order_number);
      if (!match) {
        setInvoiceError(
          order.status === "pending_payment"
            ? "Invoice is not available yet — it is generated after payment."
            : "Invoice is not available yet — please try again in a moment.",
        );
        return;
      }
      const data = await apiRequest<{ download_url: string }>(`/invoices/${match.id}/download-link/`, { cache: "no-store" });
      window.location.assign(resolvePublicBackendUrl(data.download_url));
    } catch (failure) {
      setInvoiceError(failure instanceof Error ? failure.message : "The invoice could not be downloaded.");
    } finally {
      setDownloadingInvoice(false);
    }
  }

  const way = [{ label: "Account", href: "/account" }, { label: "My Orders", href: "/orders" }, { label: number }];
  if (!order) {
    return (
      <div className="dark space-y-6 rounded-2xl bg-[#0B111A] p-4 text-slate-100 sm:p-6">
        <Breadcrumb items={way} />
        {problem === "missing" ? (
          <EmptyState icon={icons.orders} title="This order was not found" heading="h1" text="Sign in with the account you ordered with. If you ordered as a guest, track the order with your email address and tracking code.">
            <SignInLink className={buttonVariants()}>Sign in</SignInLink>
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
  const onItsWay = isOnItsWay(order);
  const expectedLong = onItsWay && order.expected_delivery_date
    ? new Intl.DateTimeFormat("en-IN", { weekday: "long", day: "numeric", month: "short", year: "numeric" }).format(new Date(order.expected_delivery_date))
    : "";
  const stepper = buildOrderStepper(order);
  const courierName = shipment?.courier ?? "";
  const trackingId = shipment?.awb_number ?? "";
  const courierUrl = courierTrackingUrl(courierName, trackingId);
  const paidAt = order.status_history.findLast((e) => e.to_status === "paid")?.created_at;

  // Build activity feed from courier events when available, else from order status history.
  const activityFeed = shipment && shipment.events.length > 0
    ? [...shipment.events].reverse().map((e) => {
        const { title, detail } = courierUpdate(e);
        return { title, description: detail, at: e.occurred_at };
      })
    : [
        ...order.status_history.slice().reverse().map((h) => ({
          title: stageName(h.to_status),
          description: "",
          at: h.created_at,
        })),
        {
          title: "Order placed",
          description: "",
          at: order.created_at,
        },
      ];

  return (
    <div className="dark space-y-6 rounded-2xl bg-[#0B111A] p-4 text-slate-100 sm:p-6">
      {/* 1. Breadcrumb Row & Order Summary Header Card */}
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Breadcrumb items={way} />
          {live && (
            <span className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-400 shadow-[0_0_12px_rgba(16,185,129,0.2)]">
              <span aria-hidden="true" className="size-2 rounded-full bg-emerald-400 motion-safe:animate-pulse" />
              Updates by itself
            </span>
          )}
        </div>

        <div className={cn(CARD, "flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between")}>
          <div className="min-w-0">
            <h1 className="font-display text-xl font-bold tracking-tight text-white sm:text-2xl">
              Order {order.order_number}
            </h1>
            <p className="mt-1 text-sm text-slate-400">{items} {items === 1 ? "item" : "items"}</p>
          </div>

          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
            <span className="font-display text-xl font-bold tabular-nums text-white">{formatPrice(order.total_inr)}</span>
            {saved > 0 && <span className="text-xs font-medium text-emerald-400">You saved {formatPrice(saved)}</span>}
            <span className="hidden text-slate-700 sm:inline">|</span>
            <span className="text-slate-400">Ordered: {formatDateTime(order.created_at)}</span>
          </div>

          <div className="flex flex-col items-start gap-1.5 sm:items-end">
            <StatusBadge status={order.status} />
          </div>
        </div>

        {error && <Alert>{error}</Alert>}
        {notice && <Alert tone="success">{notice}</Alert>}
        {order.can_pay_online && <PayNow order={order} onPaid={() => void load().catch(() => undefined)} />}
      </div>

      {/* 2-Column Responsive Grid */}
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(18rem,1fr)]">
        {/* 2. Left Column — Items and delivery */}
        <section aria-labelledby="order-items" className="min-w-0 space-y-6">
          <h2 id="order-items" className="text-xl font-bold text-white">Items and delivery</h2>

          {/* Expected delivery: the date of the order or the courier, never a promise of a time */}
          {onItsWay && (
            <div className={cn(CARD, "flex items-center gap-4 p-4 sm:p-5")}>
              <span className="grid size-11 shrink-0 place-items-center rounded-lg border border-emerald-500/20 bg-emerald-500/10 text-emerald-400">
                <icons.delivery size={20} aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="text-base font-bold text-white sm:text-lg">
                  {expectedLong ? `Expected delivery: ${expectedLong}` : "No delivery date yet"}
                </p>
                <p className="text-xs text-slate-400 sm:text-sm">
                  {expectedLong ? "This is an estimate and can change." : "The date appears here once it is known."}
                </p>
              </div>
            </div>
          )}

          {/* 5-Step Horizontal Progress Stepper */}
          <div className={cn(CARD, "p-5")}>
            <ol aria-label="Order progress" className="flex flex-col gap-6 sm:flex-row sm:gap-0">
              {stepper.map((step, index) => {
                const next = stepper[index + 1];
                const lineDone = next && next.state !== "upcoming";
                return (
                  <li
                    key={step.label}
                    aria-current={step.state === "current" ? "step" : undefined}
                    className="relative flex flex-1 gap-4 sm:flex-col sm:items-center sm:gap-2.5 sm:text-center"
                  >
                    {next && (
                      <span
                        aria-hidden="true"
                        className={cn(
                          "absolute left-[0.9375rem] top-8 h-[calc(100%-0.5rem)] border-l-2 sm:left-[calc(50%+1.25rem)] sm:top-[0.9375rem] sm:h-0 sm:w-[calc(100%-2.5rem)] sm:border-l-0 sm:border-t-2",
                          lineDone ? "border-emerald-500" : "border-dashed border-slate-700",
                        )}
                      />
                    )}
                    <span
                      className={cn(
                        "relative z-10 grid size-8 shrink-0 place-items-center rounded-full",
                        step.state === "done" && "bg-emerald-500 text-slate-950",
                        step.state === "current" && "border-2 border-teal-400 bg-teal-500/20 text-teal-300 ring-4 ring-teal-500/25 shadow-[0_0_16px_rgba(20,184,166,0.5)] motion-safe:animate-pulse",
                        step.state === "stopped" && "bg-rose-500 text-white",
                        step.state === "upcoming" && "border-2 border-dashed border-slate-600 bg-[#0B111A] text-slate-500",
                      )}
                    >
                      {step.state === "done" && <icons.check size={16} aria-hidden="true" />}
                      {step.state === "stopped" && <icons.close size={16} aria-hidden="true" />}
                      {step.state === "current" && <span className="size-2.5 rounded-full bg-teal-400" />}
                    </span>
                    <div className="min-w-0">
                      <p className={cn(
                        "text-xs sm:text-sm",
                        step.state === "current" ? "font-bold text-white" : step.state === "done" ? "font-semibold text-slate-200" : "text-slate-400",
                      )}>
                        {step.label}
                      </p>
                      {formatDateTime(step.at) && (
                        <time dateTime={step.at} className="block text-xs text-slate-400">{formatDateTime(step.at)}</time>
                      )}
                      {step.subtext && <p className="text-xs font-medium text-teal-400">{step.subtext}</p>}
                      {step.expected && <p className="text-xs text-slate-400">{step.expected}</p>}
                    </div>
                  </li>
                );
              })}
            </ol>
          </div>

          {/* What happened so far: the courier's reports, or else the order's own history */}
          <div className={cn(CARD, "space-y-4 p-5")}>
            <h3 className="text-base font-bold text-white">Order updates</h3>
            {trackingId ? (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="min-w-0 break-words text-sm text-slate-400">
                  Courier: <span className="font-medium text-slate-200">{courierName}</span>
                  {" • "}
                  Tracking number {trackingId}
                </p>
                {courierUrl && (
                  <a
                    href={courierUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={buttonVariants({ variant: "outline", className: "border-slate-700 bg-transparent text-slate-200 hover:border-emerald-500/50 hover:bg-slate-800/60" })}
                  >
                    Track on {courierName} <icons.external size={16} aria-hidden="true" />
                  </a>
                )}
              </div>
            ) : onItsWay && (
              <p className="text-sm text-slate-400">The courier and tracking number appear here once your order ships.</p>
            )}
            <ol aria-label="Delivery updates" className="max-h-56 space-y-4 overflow-y-auto pl-5 text-xs" tabIndex={0}>
              {activityFeed.map((event, index) => (
                <li key={`${event.title}-${index}`} className="relative">
                  <span
                    aria-hidden="true"
                    className={cn("absolute -left-5 top-1 size-2.5 rounded-full", index === 0 ? "bg-teal-400" : "bg-slate-600")}
                  />
                  <p className="font-semibold text-slate-200">{event.title}</p>
                  {event.description && <p className="text-slate-400">{event.description}</p>}
                  {formatDateTime(event.at) && (
                    <time dateTime={event.at} className="text-slate-400">{formatDateTime(event.at)}</time>
                  )}
                </li>
              ))}
            </ol>
          </div>

          {/* Order Item Card */}
          <div className={CARD}>
            <ul aria-label="Items in this order" className="divide-y divide-slate-800/80 px-5">
              {order.lines.map((line, idx) => (
                <li key={line.id} className="flex flex-wrap items-center justify-between gap-4 py-5">
                  <div className="flex min-w-0 items-center gap-4">
                    <ItemPicture line={line} />
                    <div className="min-w-0 space-y-1">
                      <p className="break-words font-semibold text-white">
                        {line.product_slug ? (
                          <Link href={`/products/${encodeURIComponent(line.product_slug)}`} className="hover:text-emerald-400 hover:underline">
                            {line.name}
                          </Link>
                        ) : line.name}
                      </p>
                      <p className="text-sm text-slate-400">{line.variant_title && `${line.variant_title} · `}Qty {line.quantity}</p>
                      {line.personal_text && <p className="break-words text-sm">Your text: <strong>{line.personal_text}</strong></p>}
                    </div>
                  </div>
                  <div className="flex flex-col items-end gap-2">
                    <p className="font-display text-lg font-bold tabular-nums text-white">{formatPrice(line.line_total_inr)}</p>
                    {idx === 0 && canCancel(order) && (
                      <Button variant="ghost" size="sm" className="text-rose-400 hover:bg-rose-500/10 hover:text-rose-300" onClick={() => question.current?.showModal()}>
                        Cancel Order
                      </Button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
            {order.status === "delivered" && order.lines.length > 0 && (
              <div className="border-t border-slate-800/80 px-5 py-3"><ReturnRequestForm order={order.id} lines={order.lines} /></div>
            )}
            <div className="border-t border-slate-800/80 px-5 py-3">
              <SoldBy seller={order.seller} />
            </div>
          </div>
        </section>

        {/* 3. Right Sidebar Column */}
        <div className="space-y-6">
          {address && (
            <section aria-labelledby="order-address" className="space-y-3">
              <h2 id="order-address" className="text-lg font-bold text-white">Delivery address</h2>
              <div className={cn(CARD, "p-5 text-sm")}>
                <address className="break-words not-italic text-slate-300">
                  <span className="block font-semibold text-white">{address.recipient_name}</span>
                  <span className="block">{address.line1}</span>
                  {address.line2 && <span className="block">{address.line2}</span>}
                  <span className="block">{address.city}, {address.state} {address.pin_code}</span>
                  <span className="mt-2 block text-slate-400">Phone {address.phone}</span>
                </address>
              </div>
            </section>
          )}

          <section aria-labelledby="order-payment" className="space-y-3">
            <h2 id="order-payment" className="text-lg font-bold text-white">Payment details</h2>
            <div className={cn(CARD, "p-5 text-sm")}>
              <dl className="space-y-3 text-slate-300">
                {order.lines.map((line) => (
                  <Amount key={line.id} label={line.name} note={line.quantity > 1 ? ` × ${line.quantity}` : ""} value={line.line_total_inr} />
                ))}
                {saved > 0 && <Amount label="Discount" value={saved} minus />}
                {Number(order.tax_inr) > 0 && <Amount label="GST" value={order.tax_inr} />}
                <Amount label="Shipping" value={order.shipping_inr} />
                <div className="flex items-baseline justify-between gap-4 border-t border-dashed border-slate-700 pt-4 text-white">
                  <dt className="text-base font-bold">Total</dt>
                  <dd className="font-display text-xl font-bold tabular-nums">{formatPrice(order.total_inr)}</dd>
                </div>
              </dl>
              {paidAt && (
                <p className="mt-3 text-xs text-slate-400">
                  Paid on {formatDateTime(paidAt)}
                </p>
              )}
              {order.refunds?.map((refund) => (
                <p key={refund.created_at} className="mt-2 text-sm font-semibold text-emerald-300">
                  {refund.status === "processed"
                    ? `${formatPrice(refund.amount_inr)} refunded on ${formatDateTime(refund.created_at)}`
                    : `Refund of ${formatPrice(refund.amount_inr)} started on ${formatDateTime(refund.created_at)}`}
                </p>
              ))}
            </div>
          </section>

          <div className="space-y-3">
            {!["pending_payment", "cancelled"].includes(order.status) && order.lines.some((line) => line.variant_id !== null) && (
              <>
                <Button
                  type="button"
                  variant="outline"
                  loading={reordering}
                  className="w-full border-slate-700 bg-[#151E2B] text-slate-200 hover:border-emerald-500/50 hover:bg-slate-800"
                  onClick={() => void orderAgain()}
                >
                  <icons.cart size={16} aria-hidden="true" /> {reordering ? "Adding to cart…" : "Order again"}
                </Button>
                {reorderError && <Alert>{reorderError}</Alert>}
              </>
            )}
            <Link
              href="/support"
              className={buttonVariants({ variant: "outline", className: "w-full border-slate-700 bg-[#151E2B] text-slate-200 hover:border-emerald-500/50 hover:bg-slate-800" })}
            >
              <icons.support size={16} aria-hidden="true" /> Get help with this order
            </Link>
            <div className="space-y-2 pt-1 text-center">
              <button
                type="button"
                disabled={downloadingInvoice}
                onClick={() => void downloadInvoice()}
                className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-400 hover:text-white hover:underline disabled:opacity-50"
              >
                <icons.download size={16} aria-hidden="true" />
                {downloadingInvoice ? "Preparing invoice…" : "Download Invoice"}
              </button>
              {invoiceError && <Alert>{invoiceError}</Alert>}
            </div>
          </div>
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
    <div className={minus ? "flex justify-between gap-4 font-semibold text-emerald-400" : "flex justify-between gap-4"}>
      <dt className="min-w-0 break-words">{label}{note}</dt>
      <dd className="shrink-0 tabular-nums">{minus && "-"}{formatPrice(value)}</dd>
    </div>
  );
}
