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
      className={`flex items-center justify-center rounded-lg border border-dashed border-border bg-muted p-4 text-center text-xs text-muted-foreground ${className}`}
    >
      <span>{label}</span>
    </div>
  );
}
