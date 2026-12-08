"use client";

import React from "react";

export function BusinessPurchaseToggle({
  enabled,
  onToggle,
}: {
  enabled: boolean;
  onToggle: (next: boolean) => void;
}) {
  return (
    <label className="flex items-center gap-2 text-sm font-medium text-foreground">
      <input
        type="checkbox"
        checked={enabled}
        onChange={(e) => onToggle(e.target.checked)}
        className="h-4 w-4 rounded border-border"
      />
      <span>Buying for a business? Enter GSTIN for a B2B Tax Invoice</span>
    </label>
  );
}
