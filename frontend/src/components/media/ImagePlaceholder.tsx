"use client";

export interface ImagePlaceholderProps {
  label?: string;
  className?: string;
}

export function ImagePlaceholder({
  label = "Product image pending",
  className = "",
}: ImagePlaceholderProps) {
  return (
    <div
      role="img"
      aria-label={label}
      className={`flex items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slate-100 p-4 text-center text-xs text-slate-500 ${className}`}
    >
      <span>{label}</span>
    </div>
  );
}
