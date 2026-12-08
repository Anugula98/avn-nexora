"use client";

interface MadeToOrderNoticeProps {
  productionDays?: number;
  note?: string;
}

export function MadeToOrderNotice({ productionDays, note }: MadeToOrderNoticeProps) {
  return (
    <div className="rounded-lg border border-violet-200 bg-violet-50 p-3 text-xs text-violet-900">
      <p className="font-semibold">Made to Order (3D Printed / Custom)</p>
      <p className="mt-1">
        {note ||
          (productionDays
            ? `Manufactured on demand after order confirmation. Estimated production time: ${productionDays} business days.`
            : "Manufactured on demand after order confirmation.")}
      </p>
    </div>
  );
}
