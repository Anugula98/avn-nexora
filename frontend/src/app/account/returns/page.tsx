"use client";

import Link from "next/link";
import { AccountCollection } from "@/components/storefront/AccountCollection";

interface CustomerReturn {
  id: number;
  order_id: number;
  status: string;
  return_awb: string;
  refund_amount_inr: string;
}

export default function AccountReturnsPage() {
  return (
    <AccountCollection<CustomerReturn> title="Returns" path="/returns/" empty="No return requests yet."
      action={<Link href="/orders" className="store-button store-button-secondary">View return options on your orders</Link>}>
      {(items) => (
        <ul className="divide-y divide-border rounded-md border border-border bg-surface px-4">
          {items.map((item) => (
            <li key={item.id} className="py-4 text-sm">
              <p className="font-semibold">Return #{item.id}</p>
              <p className="capitalize text-muted-foreground">{item.status.replaceAll("_", " ")}</p>
              {item.return_awb && <p>Tracking number {item.return_awb}</p>}
              {Number(item.refund_amount_inr) > 0 && <p>Refund ₹{item.refund_amount_inr}</p>}
            </li>
          ))}
        </ul>
      )}
    </AccountCollection>
  );
}
