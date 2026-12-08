"use client";

interface EstimatedDispatchDateProps {
  dispatchWindow?: string;
  warehouseCity?: string;
}

export function EstimatedDispatchDate({
  dispatchWindow = "1-2 business days",
  warehouseCity,
}: EstimatedDispatchDateProps) {
  return (
    <p className="text-xs text-slate-600">
      Estimated dispatch: <span className="font-medium text-slate-900">{dispatchWindow}</span>
      {warehouseCity ? ` from ${warehouseCity}` : ""}
    </p>
  );
}
