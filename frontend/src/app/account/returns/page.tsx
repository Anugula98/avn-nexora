"use client";

import Link from "next/link";
import { AccountCollection } from "@/components/account/AccountCollection";
import { OrderLink } from "@/components/account/OrderLink";
import { Picture } from "@/components/account/Picture";
import { ProgressSteps } from "@/components/account/ProgressSteps";
import { RecordCard } from "@/components/account/RecordCard";
import { StatusBadge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { isReturnOpen, returnGroups, returnSteps } from "@/lib/accountRecords";
import { formatPrice } from "@/lib/price";
import type { CustomerReturn } from "@/services/responses";

export default function AccountReturnsPage() {
  return (
    <AccountCollection<CustomerReturn>
      title="Returns" path="/returns/" icon={icons.returns} what="see your returns"
      empty="No return requests yet." emptyText="You can ask for a return on the page of a delivered order."
      action={<Link href="/orders" className={buttonVariants({ variant: "outline" })}>Return an item from your orders</Link>}
      filter={{ label: "Show returns", groups: returnGroups }} isOpen={isReturnOpen}
    >
      {(item) => (
        <RecordCard
          key={item.id} label={`Return ${item.id}`} title={`Return #${item.id}`}
          status={<StatusBadge status={item.status} />} date={item.created_at} picture={<Picture icon={icons.returns} />}
          footer={<ProgressSteps label={`Progress of return ${item.id}`} steps={returnSteps(item)} />}
        >
          <OrderLink number={item.order_number} />
          {item.return_awb && <p className="break-words text-sm text-muted-foreground">Tracking number {item.return_awb}</p>}
          {Number(item.refund_amount_inr) > 0 && <p className="font-semibold">Refund {formatPrice(item.refund_amount_inr)}</p>}
        </RecordCard>
      )}
    </AccountCollection>
  );
}
