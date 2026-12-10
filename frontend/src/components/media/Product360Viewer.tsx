"use client";

import { useState } from "react";
import { CloudinaryImage } from "@/components/media/CloudinaryImage";

interface Product360ViewerProps {
  frames: string[];
  alt: string;
}

export function Product360Viewer({ frames, alt }: Product360ViewerProps) {
  const [frameIndex, setFrameIndex] = useState(0);

  if (!frames.length) return null;
  const safeIndex = Math.min(frameIndex, frames.length - 1);

  return (
    <div className="space-y-2 rounded-xl border border-slate-200 bg-white p-4">
      <div className="aspect-square overflow-hidden rounded-lg bg-slate-50">
        <CloudinaryImage
          src={frames[safeIndex]}
          alt={`${alt} angle ${safeIndex + 1}`}
          width={1200}
          height={1200}
          className="h-full w-full object-contain"
        />
      </div>
      <div className="flex items-center gap-3">
        <span className="text-xs font-medium text-slate-600">360° View</span>
        <input
          type="range"
          min={0}
          max={frames.length - 1}
          value={safeIndex}
          onChange={(e) => setFrameIndex(Number(e.target.value))}
          aria-label="Rotate 360 degree preview"
          className="w-full"
        />
        <span className="text-xs text-slate-500">
          {safeIndex + 1}/{frames.length}
        </span>
      </div>
    </div>
  );
}
