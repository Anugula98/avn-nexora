"use client";

import { CloudinaryImage } from "@/components/media/CloudinaryImage";

interface ResponsiveImageProps {
  src?: string | null;
  alt: string;
  width?: number;
  height?: number;
  aspectClass?: string;
  className?: string;
  priority?: boolean;
}

export function ResponsiveImage({
  src,
  alt,
  width = 800,
  height = 800,
  aspectClass = "aspect-square",
  className = "",
  priority = false,
}: ResponsiveImageProps) {
  return (
    <div className={`overflow-hidden rounded-lg bg-slate-50 ${aspectClass} ${className}`}>
      <CloudinaryImage
        src={src}
        alt={alt}
        width={width}
        height={height}
        priority={priority}
        className="h-full w-full object-cover"
      />
    </div>
  );
}
