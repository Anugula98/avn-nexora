"use client";

import { CloudinaryImage } from "@/components/media/CloudinaryImage";

interface ColourSwatchProps {
  label: string;
  hex?: string;
  imageUrl?: string | null;
  selected?: boolean;
  onSelect?: () => void;
}

export function ColourSwatch({
  label,
  hex,
  imageUrl,
  selected = false,
  onSelect,
}: ColourSwatchProps) {
  return (
    <button
      type="button"
      onClick={onSelect}
      title={label}
      aria-pressed={selected}
      className={`inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-xs ${
        selected ? "border-slate-900 bg-slate-900 text-white" : "border-slate-300 bg-white text-slate-700"
      }`}
    >
      {imageUrl ? (
        <CloudinaryImage
          src={imageUrl}
          alt={label}
          width={80}
          height={80}
          className="h-4 w-4 rounded-full object-cover"
        />
      ) : (
        <span
          className="h-4 w-4 rounded-full border border-black/15"
          style={{ backgroundColor: hex || "#cbd5e1" }}
          aria-hidden="true"
        />
      )}
      <span>{label}</span>
    </button>
  );
}
