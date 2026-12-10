"use client";

import React, { useState } from "react";
import { checkCompatibilityApi, type CompatibilityCheckResult } from "@/services/catalog";
import { Button } from "@/components/ui/button";
import { CompatibilityStatus } from "./CompatibilityStatus";

export function CompatibilityChecker({
  sourceSlug,
  targetOptions,
  label = "Check Compatibility with Printer",
}: {
  sourceSlug: string;
  targetOptions: { slug: string; name: string }[];
  label?: string;
}) {
  const [selectedTarget, setSelectedTarget] = useState<string>(targetOptions[0]?.slug ?? "");
  const [result, setResult] = useState<CompatibilityCheckResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!targetOptions.length) return null;

  async function handleCheck() {
    if (!selectedTarget) return;
    setLoading(true);
    setError(null);
    try {
      const res = await checkCompatibilityApi({
        source_product: selectedTarget,
        target_product: sourceSlug,
      });
      setResult(res);
    } catch {
      setError("Could not evaluate compatibility right now.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="rounded-lg border border-border bg-surface p-4 space-y-3">
      <p className="text-sm font-semibold text-foreground">{label}</p>
      <div className="flex flex-wrap items-center gap-2">
        <select
          aria-label={label}
          value={selectedTarget}
          onChange={(e) => {
            setSelectedTarget(e.target.value);
            setResult(null);
          }}
          className="min-h-10 flex-1 min-w-[200px] rounded-md border border-border bg-background px-3 text-sm text-foreground"
        >
          {targetOptions.map((opt) => (
            <option key={opt.slug} value={opt.slug}>
              {opt.name}
            </option>
          ))}
        </select>
        <Button type="button" onClick={() => void handleCheck()} disabled={loading}>
          {loading ? "Checking..." : "Check Compatibility"}
        </Button>
      </div>
      {error && <p className="text-xs text-red-700 dark:text-red-300">{error}</p>}
      {result && (
        <div className="space-y-1 rounded-md border border-border bg-muted/40 p-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <CompatibilityStatus
              status={result.status}
              isVerified={result.is_verified}
              source={result.verification_source}
            />
            <span className="text-muted-foreground">Basis: {result.basis.replace(/_/g, " ")}</span>
          </div>
          {result.notes && <p className="text-muted-foreground">{result.notes}</p>}
        </div>
      )}
    </div>
  );
}
