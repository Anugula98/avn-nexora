"use client";

import { FallbackImage } from "@/components/media/FallbackImage";
import { ImagePlaceholder } from "@/components/media/ImagePlaceholder";

export interface CloudinaryImageProps {
  src?: string | null;
  alt: string;
  width: number;
  height: number;
  className?: string;
  priority?: boolean;
}

export function CloudinaryImage({
  src,
  alt,
  width,
  height,
  className = "",
  priority = false,
}: CloudinaryImageProps) {
  if (!src) {
    return <ImagePlaceholder label={alt} className={className} />;
  }

  return (
    <FallbackImage
      fallback={<ImagePlaceholder label={alt} className={className} />}
      src={src}
      alt={alt}
      width={width}
      height={height}
      loading={priority ? "eager" : "lazy"}
      decoding="async"
      className={className}
    />
  );
}
