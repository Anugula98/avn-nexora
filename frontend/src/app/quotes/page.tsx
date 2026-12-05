"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ApiError } from "@/services/api";
import { listCustomerQuotes, type QuoteRequestDto } from "@/services/quotations";

export default function CustomerQuotesPage() {
  const [quotes, setQuotes] = useState<QuoteRequestDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    listCustomerQuotes()
      .then((res) => {
        if (active) setQuotes(res);
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof ApiError
              ? err.message
              : "Sign in to view your custom print quotations."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="mx-auto max-w-5xl px-4 py-8">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-foreground">My Custom Print Quotes</h1>
          <p className="text-sm text-muted-foreground">
            Track quotation status, review pricing, and complete payment.
          </p>
        </div>
        <Link
          href="/custom-print"
          className="rounded-md bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground"
        >
          New Custom Print
        </Link>
      </div>

      {loading && <p className="text-sm text-muted-foreground">Loading quotes...</p>}
      {error && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          {error}
        </p>
      )}

      {!loading && !error && quotes.length === 0 && (
        <p className="rounded-lg border border-border bg-surface p-6 text-sm text-muted-foreground">
          You have not submitted any custom print quote requests yet.
        </p>
      )}

      <div className="space-y-3">
        {quotes.map((q) => (
          <Link
            key={q.id}
            href={`/quotes/${q.id}`}
            className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 rounded-xl border border-border bg-surface p-4 hover:border-primary transition-colors"
          >
            <div>
              <p className="font-semibold text-foreground">{q.quote_number}</p>
              <p className="text-xs text-muted-foreground">
                Status: <strong className="text-foreground">{q.status}</strong> • Created{" "}
                {new Date(q.created_at).toLocaleDateString()}
              </p>
            </div>
            <div className="text-sm font-semibold text-foreground">
              {q.final_total_inr
                ? `INR ${q.final_total_inr}`
                : q.auto_estimate_snapshot?.breakdown?.total_inr
                  ? `Est. INR ${q.auto_estimate_snapshot.breakdown.total_inr}`
                  : "Pending review"}
            </div>
          </Link>
        ))}
      </div>
    </main>
  );
}
