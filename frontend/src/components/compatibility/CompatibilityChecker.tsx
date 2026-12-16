"use client";

import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { statusLabel } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { useHydrated } from "@/hooks/useHydrated";
import { checkCompatibilityApi, type CompatibilityCheckResult } from "@/services/catalog";
import { CompatibilityStatus } from "./CompatibilityStatus";

export function CompatibilityChecker({
  sourceSlug,
  targetOptions,
  label = "Your printer",
}: {
  sourceSlug: string;
  targetOptions: { slug: string; name: string }[];
  label?: string;
}) {
  const hydrated = useHydrated();
  const [target, setTarget] = useState(targetOptions[0]?.slug ?? "");
  const [result, setResult] = useState<CompatibilityCheckResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!targetOptions.length) return null;

  async function check() {
    if (!target) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      setResult(await checkCompatibilityApi({ source_product: target, target_product: sourceSlug }));
    } catch {
      setError("The compatibility could not be checked right now. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="max-w-2xl space-y-4 rounded-lg border border-border bg-surface p-4 sm:p-6">
      <div className="flex flex-wrap items-end gap-3">
        <Field label={label} className="min-w-52 flex-1">
          <Select value={target} onChange={(event) => { setTarget(event.target.value); setResult(null); }}>
            {targetOptions.map((option) => <option key={option.slug} value={option.slug}>{option.name}</option>)}
          </Select>
        </Field>
        <Button loading={loading} disabled={!hydrated} onClick={() => void check()}>{loading ? "Checking…" : "Check"}</Button>
      </div>
      {error && <Alert>{error}</Alert>}
      <div aria-live="polite">
        {result && (
          <div className="space-y-2 text-sm">
            <CompatibilityStatus status={result.status} isVerified={result.is_verified} source={result.verification_source} />
            <p className="text-muted-foreground">Based on: {statusLabel(result.basis).toLowerCase()}</p>
            {result.notes && <p>{result.notes}</p>}
          </div>
        )}
      </div>
    </div>
  );
}
