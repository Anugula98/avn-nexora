"use client";

interface PreorderNoticeProps {
  releaseDate?: string;
  message?: string;
}

export function PreorderNotice({ releaseDate, message }: PreorderNoticeProps) {
  return (
    <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-3 text-xs text-indigo-900">
      <p className="font-semibold">Pre-order</p>
      <p className="mt-1">
        {message ||
          (releaseDate
            ? `Available for pre-order. Estimated dispatch begins ${releaseDate}.`
            : "Available for pre-order. Dispatch schedule will be shared upon allocation.")}
      </p>
    </div>
  );
}
