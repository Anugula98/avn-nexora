"use client";

import { useState } from "react";

/**
 * Photo behind a category tile. It stays invisible until it has really loaded, so a missing image
 * leaves the normal icon tile in place (see `.store-tile-photo` in globals.css).
 */
export function CategoryTileImage({ src }: { src: string }) {
  const [loaded, setLoaded] = useState(false);
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      // The image can finish before hydration, when onLoad is not attached yet.
      ref={(image) => { if (image?.complete && image.naturalWidth > 0) setLoaded(true); }}
      src={src} alt="" width={480} height={480} loading="lazy" decoding="async"
      className="store-tile-photo" data-loaded={loaded}
      onLoad={() => setLoaded(true)} onError={() => setLoaded(false)}
    />
  );
}
