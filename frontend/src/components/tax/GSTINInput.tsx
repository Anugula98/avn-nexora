"use client";

import React, { useState } from "react";
import { validateGstinApi, type GSTINValidationResult } from "@/services/tax";

export function GSTINInput({
  value,
  onChange,
  onValidated,
}: {
  value: string;
  onChange: (val: string) => void;
  onValidated?: (result: GSTINValidationResult) => void;
}) {
  const [status, setStatus] = useState<GSTINValidationResult | null>(null);
  const [checking, setChecking] = useState(false);

  async function handleBlur() {
    const trimmed = value.trim().toUpperCase();
    if (!trimmed) {
      setStatus(null);
      return;
    }
    setChecking(true);
    try {
      const res = await validateGstinApi(trimmed);
      setStatus(res);
      onValidated?.(res);
    } finally {
      setChecking(false);
    }
  }

  return (
    <div className="space-y-1">
      <label className="grid gap-1 text-sm font-medium">
        <span>Buyer GSTIN (Optional for B2B Tax Invoice)</span>
        <input
          type="text"
          maxLength={15}
          value={value}
          onChange={(e) => onChange(e.target.value.toUpperCase())}
          onBlur={() => void handleBlur()}
          placeholder="29ABCDE1234F1Z5"
          className="min-h-10 w-full rounded-md border border-border bg-surface px-3 font-mono text-sm uppercase text-foreground"
        />
      </label>
      {checking && <p className="text-xs text-muted-foreground">Validating GSTIN format...</p>}
      {status && (
        <p className={`text-xs ${status.valid_format ? "text-emerald-500" : "text-red-700 dark:text-red-300"}`}>
          {status.valid_format
            ? `Valid GSTIN format (${status.state_code} - ${status.state_name}). Registration check pending.`
            : status.error || "Invalid GSTIN format."}
        </p>
      )}
    </div>
  );
}
