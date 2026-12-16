"use client";

import Link from "next/link";
import { AccountCollection, recordList } from "@/components/storefront/AccountCollection";
import { StatusBadge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { formatPrice } from "@/lib/price";
import type { CustomerReturn } from "@/services/responses";

export default function AccountReturnsPage() {
  return (
    <AccountCollection<CustomerReturn>
      title="Returns" path="/returns/" icon={icons.returns} what="see your returns" empty="No return requests yet."
      action={<Link href="/orders" className={buttonVariants({ variant: "outline" })}>Return an item from your orders</Link>}
    >
      {(items) => (
        <ul className={recordList}>
          {items.map((item) => (
            <li key={item.id} className="flex flex-wrap items-start justify-between gap-4 py-5">
              <div className="space-y-1">
                <p className="font-display text-lg font-bold">Return #{item.id}</p>
                {item.return_awb && <p className="text-sm text-muted-foreground">Tracking number {item.return_awb}</p>}
                {Number(item.refund_amount_inr) > 0 && <p className="text-sm">Refund {formatPrice(item.refund_amount_inr)}</p>}
              </div>
              <StatusBadge status={item.status} />
            </li>
          ))}
        </ul>
      )}
    </AccountCollection>
  );
}
