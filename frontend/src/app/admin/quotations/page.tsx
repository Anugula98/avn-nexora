"use client";

import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/services/api";
import { AccessDenied, accessDeniedStatus, type DeniedStatus } from "@/components/layout/AccessDenied";
import {
  listAdminQuotes,
  type QuoteRequestDto,
  rejectAdminQuote,
  sendAdminQuote,
} from "@/services/quotations";

export default function AdminQuotationsPage() {
  const [quotes, setQuotes] = useState<QuoteRequestDto[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState("");
  const [denied, setDenied] = useState<DeniedStatus | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [priceInputs, setPriceInputs] = useState<Record<string, string>>({});
  const [notesInputs, setNotesInputs] = useState<Record<string, string>>({});

  useEffect(() => {
    let active = true;
    listAdminQuotes(statusFilter)
      .then((res) => {
        if (active) {
          setQuotes(res);
          setError("");
        }
      })
      .catch((err) => {
        if (!active) return;
        const status = accessDeniedStatus(err);
        if (status) setDenied(status);
        else setError(err instanceof ApiError ? err.message : "Could not load quotation queue.");
      })
      .finally(() => setLoaded(true));
    return () => {
      active = false;
    };
  }, [statusFilter]);

  async function handleSendQuote(q: QuoteRequestDto) {
    const subtotal =
      priceInputs[q.id] ||
      q.auto_estimate_snapshot?.breakdown?.subtotal_inr ||
      "500.00";
    try {
      const updated = await sendAdminQuote(q.id, {
        final_subtotal_inr: subtotal,
        shipping_inr: "80.00",
        staff_notes: notesInputs[q.id] || "",
      });
      setQuotes((prev) => prev.map((item) => (item.id === q.id ? updated : item)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not send quote.");
    }
  }

  async function handleReject(q: QuoteRequestDto) {
    try {
      const updated = await rejectAdminQuote(q.id, notesInputs[q.id] || "Rejected by staff");
      setQuotes((prev) => prev.map((item) => (item.id === q.id ? updated : item)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not reject quote.");
    }
  }

  if (denied) return <AccessDenied title="Quotation Management" status={denied} />;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-foreground">Quotation Management</h1>
          <p className="text-sm text-muted-foreground">
            Review custom 3D model estimates, adjust pricing, and send quotes to customers.
          </p>
        </div>
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
        >
          <option value="">All Statuses</option>
          <option value="submitted">Submitted</option>
          <option value="under_review">Under Review</option>
          <option value="quoted">Quoted</option>
          <option value="revision_requested">Revision Requested</option>
          <option value="accepted">Accepted</option>
          <option value="paid">Paid</option>
        </select>
      </div>

      {error && (
        <p role="alert" className="text-sm text-red-700 dark:text-red-400">
          {error}
        </p>
      )}

      <div className="space-y-4">
        {!loaded && (
          <p role="status" className="text-sm text-muted-foreground">Loading quote requests…</p>
        )}
        {loaded && !error && quotes.length === 0 && (
          <p className="text-sm text-muted-foreground">No quote requests match this filter.</p>
        )}
        {quotes.map((q) => (
          <div key={q.id} role="group" aria-label={`Quote ${q.quote_number}`} className="rounded-xl border border-border bg-surface p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-semibold text-foreground">
                  {q.quote_number} — {q.customer_email}
                </p>
                <p className="text-xs text-muted-foreground">
                  Status: <strong className="text-foreground">{q.status}</strong> • Auto-estimate:{" "}
                  {q.auto_estimate_snapshot?.breakdown?.total_inr
                    ? `INR ${q.auto_estimate_snapshot.breakdown.total_inr}`
                    : "N/A"}
                </p>
              </div>
              <span className="text-xs text-muted-foreground">
                Submitted {new Date(q.created_at).toLocaleString()}
              </span>
            </div>

            {q.customer_notes && (
              <p className="text-xs text-muted-foreground">
                Customer notes: <span className="text-foreground">{q.customer_notes}</span>
              </p>
            )}

            {["submitted", "under_review", "revision_requested", "quoted"].includes(q.status) && (
              <div className="grid gap-3 sm:grid-cols-4 items-end">
                <div>
                  <label htmlFor={`quote-price-${q.id}`} className="block text-xs font-medium text-muted-foreground mb-1">
                    Final Subtotal (INR)
                  </label>
                  <input
                    id={`quote-price-${q.id}`}
                    type="number"
                    step="0.01"
                    value={
                      priceInputs[q.id] ??
                      q.final_subtotal_inr ??
                      q.auto_estimate_snapshot?.breakdown?.subtotal_inr ??
                      "500.00"
                    }
                    onChange={(e) =>
                      setPriceInputs({ ...priceInputs, [q.id]: e.target.value })
                    }
                    className="w-full rounded-md border border-border bg-background px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label htmlFor={`quote-notes-${q.id}`} className="block text-xs font-medium text-muted-foreground mb-1">
                    Staff Notes
                  </label>
                  <input
                    id={`quote-notes-${q.id}`}
                    type="text"
                    value={notesInputs[q.id] ?? q.staff_notes}
                    onChange={(e) =>
                      setNotesInputs({ ...notesInputs, [q.id]: e.target.value })
                    }
                    className="w-full rounded-md border border-border bg-background px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div className="flex gap-2">
                  <Button size="sm" onClick={() => handleSendQuote(q)}>
                    Send Quote
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => handleReject(q)}>
                    Reject
                  </Button>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
