"use client";

import Link from "next/link";
import { AccountCollection } from "@/components/account/AccountCollection";
import { RecordCard } from "@/components/account/RecordCard";
import { ItemPicture } from "@/components/orders/ItemPicture";
import { StatusBadge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { isFinished, orderGroups } from "@/lib/accountRecords";
import { formatDate } from "@/lib/date";
import { formatPrice } from "@/lib/price";
import type { CustomerOrder } from "@/services/responses";

export default function OrdersPage() {
  return (
    <AccountCollection<CustomerOrder>
      title="My Orders" path="/orders/" icon={icons.orders} what="see your orders"
      empty="No orders found." emptyText="Your orders appear here after checkout."
      emptyAction={<Link href="/shop" className={buttonVariants()}>Browse products</Link>}
      action={<Link href="/shop" className={buttonVariants({ variant: "outline" })}>Continue shopping</Link>}
      guests={(
        <p className="text-center text-sm text-muted-foreground">
          Ordered without an account? <Link href="/tracking" className="font-semibold text-primary underline">Track your order</Link>
        </p>
      )}
      filter={{ label: "Show orders", groups: orderGroups }} isOpen={(order) => !isFinished(order)}
    >
      {(order) => {
        const [first, ...others] = order.lines;
        return (
          <RecordCard
            key={order.id} label={`Order ${order.order_number}`} title={order.order_number}
            href={`/orders/${encodeURIComponent(order.order_number)}`}
            status={<StatusBadge status={order.status} />} date={order.created_at}
            picture={<ItemPicture line={first} more={others.length} />}
          >
            {first && (
              <p className="break-words">
                {first.name}
                {others.length > 0 && <span className="text-muted-foreground"> and {others.length} more</span>}
              </p>
            )}
            <p className="font-display text-lg font-bold tabular-nums">{formatPrice(order.total_inr)}</p>
            {order.expected_delivery_date && !isFinished(order) && (
              <p className="text-sm text-muted-foreground">
                Expected delivery: {formatDate(order.expected_delivery_date)}
              </p>
            )}
          </RecordCard>
        );
      }}
    </AccountCollection>
  );
}
