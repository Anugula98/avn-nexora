"use client";

import { useState } from "react";
import { CloudinaryImage } from "@/components/media/CloudinaryImage";
import { ImagePlaceholder } from "@/components/media/ImagePlaceholder";

export interface GalleryItem {
  id: string | number;
  url: string;
  alt: string;
  isGenericIllustration?: boolean;
}

interface ProductGalleryProps {
  items: GalleryItem[];
  productName: string;
}

export function ProductGallery({ items, productName }: ProductGalleryProps) {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const current = items[selectedIndex];

  if (!items.length) {
    return <ImagePlaceholder label={productName} className="aspect-square w-full" />;
  }

  return (
    <div className="space-y-3">
      <div className="relative aspect-square overflow-hidden rounded-xl border border-border bg-surface">
        <CloudinaryImage
          src={current.url}
          alt={current.alt || productName}
          width={1200}
          height={1200}
          priority
          className="h-full w-full object-contain"
        />
        {current.isGenericIllustration ? (
          <span className="absolute bottom-2 left-2 rounded border border-border bg-surface px-2 py-0.5 text-[11px] text-foreground">
            Generic product illustration
          </span>
        ) : null}
      </div>
      {items.length > 1 ? (
        <div className="flex gap-2 overflow-x-auto pb-1">
          {items.map((item, idx) => (
            <button
              key={item.id}
              type="button"
              aria-label={item.alt || `Product image ${idx + 1}`}
              aria-pressed={idx === selectedIndex}
              onClick={() => setSelectedIndex(idx)}
              className={`h-16 w-16 shrink-0 overflow-hidden rounded-lg border ${
                idx === selectedIndex ? "border-primary ring-1 ring-primary" : "border-border"
              }`}
            >
              <CloudinaryImage
                src={item.url}
                alt=""
                width={200}
                height={200}
                className="h-full w-full object-cover"
              />
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
