"use client";

import React, { useEffect, useState } from "react";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, apiRequest } from "@/services/api";
import { AccessDenied, accessDeniedStatus, type DeniedStatus } from "@/components/layout/AccessDenied";

interface GSTSummary {
  financial_year: string;
  net_total_inr: string;
  net_cgst_inr: string;
  net_sgst_inr: string;
  net_igst_inr: string;
  invoice_count: string;
  credit_note_count: string;
}

interface Mismatch {
  id: number;
  provider_payment_id: string;
  local_status: string;
  provider_status: string;
}

export default function AdminFinancePage() {
  const [summary, setSummary] = useState<GSTSummary | null>(null);
  const [mismatches, setMismatches] = useState<Mismatch[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [denied, setDenied] = useState<DeniedStatus | null>(null);

  useEffect(() => {
    Promise.all([
      apiRequest<GSTSummary>("/admin/invoices/gst-summary/"),
      apiRequest<Mismatch[]>("/admin/payments/reconciliation/"),
    ])
      .then(([s, m]) => {
        setSummary(s);
        setMismatches(m);
      })
      .catch((err) => {
        const status = accessDeniedStatus(err);
        if (status) setDenied(status);
        else setError(err instanceof ApiError ? err.message : "Could not load finance data.");
      });
  }, []);

  if (denied) return <AccessDenied title="Finance Cockpit" status={denied} />;

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Finance Cockpit</h1>
      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}
      {summary && (
        <div className="grid gap-4 md:grid-cols-4">
          <Card>
            <CardHeader>
              <CardTitle>₹{summary.net_total_inr}</CardTitle>
              <CardDescription>Net Invoiced ({summary.financial_year})</CardDescription>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>₹{summary.net_cgst_inr}</CardTitle>
              <CardDescription>Net CGST</CardDescription>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>₹{summary.net_sgst_inr}</CardTitle>
              <CardDescription>Net SGST</CardDescription>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>₹{summary.net_igst_inr}</CardTitle>
              <CardDescription>Net IGST</CardDescription>
            </CardHeader>
          </Card>
        </div>
      )}
      <Card>
        <CardHeader>
          <CardTitle>Reconciliation Mismatches ({mismatches.length})</CardTitle>
          <CardDescription>Flagged by daily payment reconciliation.</CardDescription>
        </CardHeader>
        {mismatches.length === 0 ? (
          <p className="text-sm text-muted-foreground">No unresolved mismatches.</p>
        ) : (
          <ul className="space-y-2 text-sm">
            {mismatches.map((m) => (
              <li key={m.id} className="rounded border border-border p-2">
                {m.provider_payment_id}: local={m.local_status} vs provider={m.provider_status}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
