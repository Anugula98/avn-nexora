"use client";

interface LowStockIndicatorProps {
  isLowStock: boolean;
  label?: string;
}

export function LowStockIndicator({
  isLowStock,
  label = "Limited stock available",
}: LowStockIndicatorProps) {
  if (!isLowStock) return null;
  return (
    <p className="inline-flex items-center gap-1.5 text-xs font-medium text-amber-700">
      <span className="h-2 w-2 rounded-full bg-amber-500" aria-hidden="true" />
      <span>{label}</span>
    </p>
  );
}
