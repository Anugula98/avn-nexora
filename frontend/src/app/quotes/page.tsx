"use client";

import Link from "next/link";
import { AccountCollection } from "@/components/account/AccountCollection";
import { Picture } from "@/components/account/Picture";
import { RecordCard } from "@/components/account/RecordCard";
import { StatusBadge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { isQuoteOpen, quoteGroups } from "@/lib/accountRecords";
import { formatPrice } from "@/lib/price";
import type { QuoteRequestDto } from "@/services/quotations";

function QuotePrice({ quote }: { quote: QuoteRequestDto }) {
  const estimate = quote.auto_estimate_snapshot?.breakdown?.total_inr;
  if (quote.final_total_inr) return <p className="font-display text-lg font-bold tabular-nums">{formatPrice(quote.final_total_inr)}</p>;
  return <p className="text-muted-foreground">{estimate ? `Estimate ${formatPrice(estimate)}` : "Price pending"}</p>;
}

export default function CustomerQuotesPage() {
  return (
    <AccountCollection<QuoteRequestDto>
      title="My Custom Print Quotes" text="See the status, check the price and pay."
      path="/quotations/" icon={icons.quotations} what="see your quotations"
      empty="No quotations yet." emptyText="Upload a 3D file to get a price for printing it."
      emptyAction={<Link href="/custom-print" className={buttonVariants()}>Upload a 3D file</Link>}
      action={<Link href="/custom-print" className={buttonVariants()}>New custom print</Link>}
      filter={{ label: "Show quotations", groups: quoteGroups }} isOpen={isQuoteOpen}
    >
      {(quote) => (
        <RecordCard
          key={quote.id} label={`Quotation ${quote.quote_number}`} title={quote.quote_number} href={`/quotes/${quote.id}`}
          status={<StatusBadge status={quote.status} />} date={quote.created_at} picture={<Picture icon={icons.quotations} />}
        >
          <QuotePrice quote={quote} />
        </RecordCard>
      )}
    </AccountCollection>
  );
}
