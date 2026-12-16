"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AccountHeader } from "@/components/account/AccountHeader";
import { StatusBadge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { Loading, SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState, SignInNeeded } from "@/components/ui/states";
import { formatDate } from "@/lib/date";
import { formatPrice } from "@/lib/price";
import { ApiError } from "@/services/api";
import { listCustomerQuotes, type QuoteRequestDto } from "@/services/quotations";

function quotePrice(quote: QuoteRequestDto): string {
  if (quote.final_total_inr) return formatPrice(quote.final_total_inr);
  const estimate = quote.auto_estimate_snapshot?.breakdown?.total_inr;
  return estimate ? `Estimate ${formatPrice(estimate)}` : "Price pending";
}

export default function CustomerQuotesPage() {
  const [quotes, setQuotes] = useState<QuoteRequestDto[] | null>(null);
  const [problem, setProblem] = useState<"signIn" | "failed" | null>(null);

  const load = useCallback(() => listCustomerQuotes().then(
    (rows) => { setQuotes(rows); setProblem(null); },
    (err) => setProblem(err instanceof ApiError && [401, 403].includes(err.status) ? "signIn" : "failed"),
  ), []);
  useEffect(() => { void load(); }, [load]);

  return (
    <div className="mx-auto max-w-4xl space-y-6 py-4">
      <AccountHeader
        title="My Custom Print Quotes" text="See the status, check the price and pay."
        action={<Link href="/custom-print" className={buttonVariants()}>New custom print</Link>}
      />
      {!quotes ? (
        problem === "signIn" ? <SignInNeeded what="see your quotations" />
          : problem ? <ErrorState title="Your quotations could not be loaded" onRetry={() => void load()} />
            : <Loading label="Loading quotes…"><SkeletonRows /></Loading>
      ) : quotes.length === 0 ? (
        <EmptyState icon={icons.quotations} title="No quotations yet." text="Upload a 3D file to get a price for printing it.">
          <Link href="/custom-print" className={buttonVariants()}>Upload a 3D file</Link>
        </EmptyState>
      ) : (
        <ul className="space-y-4">
          {quotes.map((quote) => (
            <li key={quote.id}>
              <Link href={`/quotes/${quote.id}`} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 rounded-lg border border-border bg-surface p-4 hover:border-primary sm:px-6 sm:py-5">
                <span className="min-w-0 space-y-1">
                  <span className="block font-display text-lg font-bold">{quote.quote_number}</span>
                  <span className="block text-sm text-muted-foreground">Requested on {formatDate(quote.created_at)}</span>
                </span>
                <span className="flex flex-wrap items-center gap-4">
                  <StatusBadge status={quote.status} />
                  <strong>{quotePrice(quote)}</strong>
                  <icons.right size={20} className="text-muted-foreground" aria-hidden="true" />
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
