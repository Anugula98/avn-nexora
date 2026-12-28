"use client";

import { useRail } from "@/components/banners/Rail";
import { PagePicture } from "@/components/ui/page-picture";
import type { AboutPicture } from "@/services/about";

/** Photos of parts we made, in a row that scrolls sideways. */
export function ServiceGallery({ service, pictures }: { service: string; pictures: AboutPicture[] }) {
  const { list, onScroll, arrows } = useRail(`pictures of ${service}`);
  return (
    <div className="mt-8">
      <div className="mb-4 flex min-h-11 items-center justify-between gap-4">
        <h3 className="font-display text-xl font-bold">Our prints</h3>
        {arrows}
      </div>
      {/* Focusable, so that the arrow keys can scroll it. */}
      <ul ref={list} onScroll={onScroll} tabIndex={0} aria-label={`Our prints: ${service}`} className="pg-gallery">
        {pictures.map((picture, index) => (
          <li key={`${picture.src}-${index}`}><PagePicture picture={picture} sizes="(max-width: 640px) 82vw, (max-width: 900px) 46vw, 420px" /></li>
        ))}
      </ul>
    </div>
  );
}
