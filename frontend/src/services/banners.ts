import { cache } from "react";
import { getServerApiBase } from "./catalog";
import type { StorefrontLink } from "./storefront";

interface BannerPicture { src: string; srcset: string; mobileSrcset: string }

/** One banner as /api/banners/ sends it. Staff edit banners in Wagtail. */
export interface Banner {
  id: number;
  name: string;
  media: "image" | "video" | "printer";
  title: string;
  text: string;
  buttons: { text: string; link: string }[];
  /** `light` is the picture for light mode. Without one the banner stays dark there. */
  image: BannerPicture & { alt: string; light?: BannerPicture | null } | null;
  video: string;
}

export interface Banners {
  hero: Banner[];
  promo: Banner[];
  announcement: Banner[];
}

const NONE: Banners = { hero: [], promo: [], announcement: [] };

/** The live banners. None when the request fails: the page then shows its own hero and message. */
export const getBanners = cache(async (): Promise<Banners> => {
  try {
    const base = getServerApiBase().replace(/\/api\/v1$/, "/api/banners/");
    const response = await fetch(base, { signal: AbortSignal.timeout(3500), next: { revalidate: 30 } });
    if (!response.ok) return NONE;
    const { hero, promo, announcement } = (await response.json()) as Partial<Banners>;
    return { hero: hero ?? [], promo: promo ?? [], announcement: announcement ?? [] };
  } catch {
    return NONE;
  }
});

/** Whether this banner looks dark in light mode too: its picture or video has no light version. */
export function staysDark({ media, image }: Banner): boolean {
  return media === "video" || (!!image && !image.light);
}

/** The first live message bar banner. Its button, if any, is the link of the whole bar. */
export function bannerAnnouncement({ announcement: [first] }: Banners): StorefrontLink | undefined {
  return first && { label: first.title, href: first.buttons[0]?.link ?? "" };
}
