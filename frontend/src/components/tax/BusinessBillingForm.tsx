"use client";

import React from "react";
import { GSTINInput } from "./GSTINInput";

export function BusinessBillingForm({
  gstin,
  legalName,
  billingAddress,
  onGstinChange,
  onLegalNameChange,
  onBillingAddressChange,
}: {
  gstin: string;
  legalName: string;
  billingAddress: string;
  onGstinChange: (v: string) => void;
  onLegalNameChange: (v: string) => void;
  onBillingAddressChange: (v: string) => void;
}) {
  return (
    <div className="space-y-3 rounded-lg border border-border bg-surface p-4">
      <p className="text-sm font-semibold text-foreground">B2B GST Billing Details</p>
      <GSTINInput value={gstin} onChange={onGstinChange} />
      <label className="grid gap-1 text-sm font-medium">
        <span>Registered Legal Name</span>
        <input
          type="text"
          value={legalName}
          onChange={(e) => onLegalNameChange(e.target.value)}
          className="min-h-10 w-full rounded-md border border-border bg-background px-3 text-sm text-foreground"
        />
      </label>
      <label className="grid gap-1 text-sm font-medium">
        <span>Registered Business Address</span>
        <textarea
          rows={2}
          value={billingAddress}
          onChange={(e) => onBillingAddressChange(e.target.value)}
          className="w-full rounded-md border border-border bg-background p-2.5 text-sm text-foreground"
        />
      </label>
    </div>
  );
}
