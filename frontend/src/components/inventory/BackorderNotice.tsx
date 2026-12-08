"use client";

interface BackorderNoticeProps {
  leadTimeDays?: number;
  message?: string;
}

export function BackorderNotice({ leadTimeDays, message }: BackorderNoticeProps) {
  return (
    <div className="rounded-lg border border-sky-200 bg-sky-50 p-3 text-xs text-sky-900">
      <p className="font-semibold">Backorder Notice</p>
      <p className="mt-1">
        {message ||
          (leadTimeDays
            ? `Currently out of immediate stock. Orders placed today ship in approximately ${leadTimeDays} business days.`
            : "Currently out of immediate stock and available on backorder.")}
      </p>
    </div>
  );
}
