"use client";

interface ProductVideoProps {
  src: string;
  posterUrl?: string;
  title?: string;
}

export function ProductVideo({ src, posterUrl, title = "Product demo video" }: ProductVideoProps) {
  return (
    <div className="overflow-hidden rounded-xl border border-slate-200 bg-black">
      <video
        src={src}
        poster={posterUrl}
        controls
        preload="metadata"
        aria-label={title}
        className="aspect-video w-full"
      />
    </div>
  );
}
