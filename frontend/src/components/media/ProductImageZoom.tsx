"use client";

import { useState } from "react";
import { CloudinaryImage } from "@/components/media/CloudinaryImage";

interface ProductImageZoomProps {
  src: string;
  alt: string;
}

export function ProductImageZoom({ src, alt }: ProductImageZoomProps) {
  const [zoomed, setZoomed] = useState(false);

  return (
    <button
      type="button"
      onClick={() => setZoomed((prev) => !prev)}
      aria-label={zoomed ? "Reset image zoom" : "Zoom product image"}
      className="relative block w-full overflow-hidden rounded-xl border border-slate-200 bg-white"
    >
      <CloudinaryImage
        src={src}
        alt={alt}
        width={1600}
        height={1600}
        className={`h-full w-full object-contain transition-transform duration-200 ${
          zoomed ? "scale-150 cursor-zoom-out" : "scale-100 cursor-zoom-in"
        }`}
      />
    </button>
  );
}
