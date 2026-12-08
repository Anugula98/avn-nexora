import React from "react";
import type { GSTEstimateResult } from "@/services/tax";
import { GSTBreakdown } from "./GSTBreakdown";

export function CheckoutTaxSummary({ estimate }: { estimate: GSTEstimateResult | null }) {
  if (!estimate) return null;
  return (
    <div className="space-y-2">
      <p className="text-sm font-semibold text-foreground">
        Estimated GST Breakdown ({estimate.supply_type === "intra_state" ? "Intra-State" : "Inter-State"})
      </p>
      <GSTBreakdown breakdown={estimate} />
    </div>
  );
}
