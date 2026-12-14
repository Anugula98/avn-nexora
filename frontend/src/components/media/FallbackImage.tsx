"use client";

import { useState, type ComponentPropsWithoutRef, type ReactNode } from "react";

/**
 * An image that shows `fallback` instead of a broken picture when its address does not load, for
 * example while Cloudinary is down.
 */
export function FallbackImage({ fallback = null, src, alt, ...rest }: ComponentPropsWithoutRef<"img"> & { alt: string; fallback?: ReactNode }) {
  const [failedSrc, setFailedSrc] = useState<typeof src>();
  if (src && failedSrc === src) return <>{fallback}</>;
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      {...rest}
      // The error can happen before hydration, when onError is not attached yet.
      ref={(image) => { if (src && image?.complete && image.naturalWidth === 0 && image.currentSrc) setFailedSrc(src); }}
      src={src} alt={alt} onError={() => setFailedSrc(src)}
    />
  );
}
