"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AccountHeader } from "@/components/account/AccountHeader";
import { AccountShell } from "@/components/account/AccountShell";
import { ItemPicture } from "@/components/orders/ItemPicture";
import { LiveNote } from "@/components/orders/LiveNote";
import { StatusBadge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { Loading, SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState, SignInNeeded } from "@/components/ui/states";
import { usePolling } from "@/hooks/usePolling";
import { formatDate } from "@/lib/date";
import { isFinished, ORDER_POLL_MS, orderGroups } from "@/lib/orders";
import { formatPrice } from "@/lib/price";
import { cn } from "@/lib/utils";
import { ApiError, apiRequest } from "@/services/api";
import type { CustomerOrder } from "@/services/responses";

export default function OrdersPage() {
  const [orders, setOrders] = useState<CustomerOrder[] | null>(null);
  const [problem, setProblem] = useState<"signIn" | "failed" | null>(null);
  const [group, setGroup] = useState("All");

  const load = useCallback(() => apiRequest<CustomerOrder[]>("/orders/").then(
    (rows) => { setOrders(rows); setProblem(null); },
    (err) => setProblem(err instanceof ApiError && [401, 403].includes(err.status) ? "signIn" : "failed"),
  ), []);
  useEffect(() => { void load(); }, [load]);

  const live = !!orders?.some((order) => !isFinished(order));
  usePolling(async (signal) => {
    const latest = await apiRequest<CustomerOrder[]>("/orders/", { signal });
    if (!signal.aborted) setOrders(latest);
  }, live, false, ORDER_POLL_MS);

  // Only groups with orders in them. The chosen one can become empty while the page is open.
  const groups = [
    { name: "All", orders: orders ?? [] },
    ...orderGroups.map(({ name, statuses }) => ({ name, orders: (orders ?? []).filter((order) => statuses.includes(order.status)) })),
  ].filter((item) => item.orders.length);
  const chosen = groups.find((item) => item.name === group) ?? groups[0];

  return (
    <AccountShell>
      <AccountHeader
        title="My Orders"
        action={<Link href="/shop" className={buttonVariants({ variant: "outline" })}>Continue shopping</Link>}
      />
      {!orders ? (
        problem === "signIn" ? (
          <>
            <SignInNeeded what="see your orders" />
            <p className="text-center text-sm text-muted-foreground">
              Ordered without an account? <Link href="/tracking" className="font-semibold text-primary underline">Track your order</Link>
            </p>
          </>
        ) : problem ? <ErrorState title="Your orders could not be loaded" onRetry={() => void load()} />
          : <Loading label="Loading orders…"><SkeletonRows /></Loading>
      ) : !chosen ? (
        <EmptyState icon={icons.orders} title="No orders found." text="Your orders appear here after checkout.">
          <Link href="/shop" className={buttonVariants()}>Browse products</Link>
        </EmptyState>
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div role="group" aria-label="Show orders" className="flex flex-wrap gap-2">
              {groups.map((item) => (
                <button
                  key={item.name} type="button" aria-pressed={item === chosen} onClick={() => setGroup(item.name)}
                  className={cn("min-h-11 rounded-full border px-4 text-sm font-semibold", item === chosen ? "border-primary bg-primary/10 text-primary" : "border-input text-muted-foreground hover:text-foreground")}
                >
                  {item.name} ({item.orders.length})
                </button>
              ))}
            </div>
            {live && <LiveNote />}
          </div>
          <ul aria-label="Your orders" className="space-y-4">
            {chosen.orders.map((order) => {
              const [first, ...others] = order.lines;
              return (
                <li key={order.id}><div role="group" aria-label={`Order ${order.order_number}`} className="relative rounded-lg border border-border bg-surface p-4 hover:border-primary sm:p-6">
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                    <span aria-live="polite"><StatusBadge status={order.status} /></span>
                    {formatDate(order.created_at) && <time dateTime={order.created_at} className="text-sm text-muted-foreground">{formatDate(order.created_at)}</time>}
                  </div>
                  <div className="mt-4 flex items-center gap-4">
                    <ItemPicture line={first} more={others.length} />
                    <div className="min-w-0 flex-1 space-y-1">
                      {/* The link covers the whole card. */}
                      <Link href={`/orders/${encodeURIComponent(order.order_number)}`} className="break-all font-semibold text-primary after:absolute after:inset-0 after:rounded-lg">
                        {order.order_number}
                      </Link>
                      {first && (
                        <p className="break-words">
                          {first.name}
                          {others.length > 0 && <span className="text-muted-foreground"> and {others.length} more</span>}
                        </p>
                      )}
                      <p className="font-display text-lg font-bold tabular-nums">{formatPrice(order.total_inr)}</p>
                    </div>
                    <icons.right size={20} className="shrink-0 text-muted-foreground" aria-hidden="true" />
                  </div>
                </div></li>
              );
            })}
          </ul>
        </>
      )}
    </AccountShell>
  );
}
