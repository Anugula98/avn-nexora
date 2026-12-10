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
      <div className="relative aspect-square overflow-hidden rounded-xl border border-slate-200 bg-white">
        <CloudinaryImage
          src={current.url}
          alt={current.alt || productName}
          width={1200}
          height={1200}
          priority
          className="h-full w-full object-contain"
        />
        {current.isGenericIllustration ? (
          <span className="absolute bottom-2 left-2 rounded bg-slate-900/80 px-2 py-0.5 text-[11px] text-white">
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
              onClick={() => setSelectedIndex(idx)}
              className={`h-16 w-16 shrink-0 overflow-hidden rounded-lg border ${
                idx === selectedIndex ? "border-slate-900 ring-1 ring-slate-900" : "border-slate-200"
              }`}
            >
              <CloudinaryImage
                src={item.url}
                alt={item.alt}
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
