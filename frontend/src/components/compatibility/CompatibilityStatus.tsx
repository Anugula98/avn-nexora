import React from "react";
import { AlertTriangle, CheckCircle2, HelpCircle, Sparkles } from "lucide-react";

export function CompatibilityStatus({
  status,
  isVerified,
  source,
}: {
  status: "compatible" | "potential_compatible" | "incompatible" | "unknown";
  isVerified?: boolean;
  source?: string;
}) {
  if (status === "compatible" && isVerified) {
    return (
      <span
        className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-500"
        title={source ? `Verified: ${source}` : "Manufacturer / lab verified compatibility"}
      >
        <CheckCircle2 size={13} aria-hidden="true" />
        Verified Compatible
      </span>
    );
  }
  if (status === "potential_compatible") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-0.5 text-xs font-semibold text-amber-500">
        <Sparkles size={13} aria-hidden="true" />
        Rule-Based Candidate (Unverified)
      </span>
    );
  }
  if (status === "incompatible") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-red-500/15 px-2.5 py-0.5 text-xs font-semibold text-red-700 dark:text-red-300">
        <AlertTriangle size={13} aria-hidden="true" />
        Not Compatible
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-muted px-2.5 py-0.5 text-xs font-semibold text-muted-foreground">
      <HelpCircle size={13} aria-hidden="true" />
      Compatibility Unknown
    </span>
  );
}
