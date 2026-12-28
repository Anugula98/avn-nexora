import type { AboutPicture } from "@/services/about";
import { editorialImageUrl } from "@/services/storefront";

/** Our own pictures, until staff choose others in Wagtail. */
export const ownPictures: Record<string, string | undefined> = {
  hero: "/storefront/pages/hero0.webp",
  who: "/storefront/pages/spool-close-up.webp",
  "/shop": "/storefront/pages/family.webp",
  "/custom-print": "/storefront/pages/phone-case.webp",
  "/b2b": "/storefront/pages/corp.webp",
};

/** A picture from Wagtail, or our own while staff have not chosen one. */
export function PagePicture({ picture, own, alt = "", sizes, first = false, className }: {
  picture: AboutPicture | null; own?: string; alt?: string; sizes: string; first?: boolean; className?: string;
}) {
  const src = picture ? editorialImageUrl(picture.src) : own;
  if (!src) return null;
  const srcSet = picture?.srcset.split(", ").map((item) => {
    const [url, width] = item.split(" "); // the width stays outside the address, or it is encoded into it
    return width ? `${editorialImageUrl(url)} ${width}` : editorialImageUrl(item);
  }).join(", ");
  return (
    // eslint-disable-next-line @next/next/no-img-element -- already resized by Wagtail, or a small file of our own
    <img
      src={src} srcSet={srcSet || undefined} sizes={srcSet ? sizes : undefined} alt={picture ? picture.alt : alt}
      loading={first ? "eager" : "lazy"} fetchPriority={first ? "high" : undefined} className={className}
    />
  );
}
