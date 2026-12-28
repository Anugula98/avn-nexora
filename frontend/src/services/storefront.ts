import { cache } from "react";
import type { AboutContactInfo, AboutPicture } from "./about";
import { getServerApiBase, type Product } from "./catalog";

export interface StorefrontLink {
  label: string;
  href: string;
  description?: string;
  /** Set on category links only. */
  image_url?: string;
  /** Menu category links only: the still picture, and the strip of 11 angles that turns it. */
  menu_image?: string;
  menu_turntable?: string;
  /** Home page category links only: the category's own picture, uncropped. */
  picture?: string;
  /** Home page category links only: the built-in 3D model, and a .glb file that replaces it. */
  model?: string;
  glb?: string;
  children?: StorefrontLink[];
}

export interface StorefrontImage {
  src: string;
  alt: string;
  width?: number;
  height?: number;
  srcSet?: { src: string; width: number }[];
}

export interface StorefrontSection {
  id: string;
  kind: string;
  eyebrow?: string;
  title?: string;
  description?: string;
  image?: StorefrontImage | null;
  mobileImage?: StorefrontImage | null;
  links?: StorefrontLink[];
  products?: Product[];
  background?: "surface" | "muted" | "graphite";
  layout?: "grid" | "split" | "stack";
}

/** Names of the built-in models in three/models.js. */
export type CategoryModel = "printer" | "spools" | "resin" | "scanner" | "hotend" | "accessories" | "services";

export interface StorefrontColour {
  name: string;
  hex: string;
}

export interface Storefront {
  title: string;
  subtitle: string;
  description: string;
  seoTitle: string;
  seoDescription: string;
  /** Link-preview picture, set in Django admin. */
  shareImage?: { url: string; width: number; height: number; alt: string } | null;
  /** 3D banner settings. Empty values fall back to the hero section. */
  hero3d?: { title: string; text: string; part: "vase" | "gear" | "lamp"; colours: StorefrontColour[] };
  sections: StorefrontSection[];
  /** Filaments on sale, for the moving strip. `hex` is "" where no variant has a colour value. */
  filaments?: { label: string; href: string; hex: string }[];
  /** The kinds of product on sale now, such as "filament". */
  productTypes?: string[];
  announcement: StorefrontLink[];
  navigation: StorefrontLink[];
  footer: StorefrontLink[];
  /** The brands with a product on sale. */
  brands?: StorefrontLink[];
}

/** The Services page, written in Wagtail. */
export interface ServicesContent {
  title: string;
  seoTitle: string;
  seoDescription: string;
  heroTitle: string;
  heroText: string;
  heroPicture: AboutPicture | null;
  services: {
    title: string; text: string; link_label: string; href: string; picture: AboutPicture | null;
    /** Short labels, and photos of our own prints. Missing while an older API still answers. */
    materials?: string[]; pictures?: AboutPicture[];
  }[];
  steps: { title: string; text: string }[];
}

export interface EditorialContent {
  title: string;
  intro: string;
  seoTitle: string;
  seoDescription: string;
  sections: StorefrontSection[];
}

/** The content, or null when there is none. Throws when the API does not answer properly. */
async function loadEditorial<T>(path: string): Promise<T | null> {
  const base = getServerApiBase().replace(/\/api\/v1$/, "/api/v2/cms");
  const response = await fetch(`${base}/${path}`, {
    signal: AbortSignal.timeout(3500),
    next: { revalidate: 30 },
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`Editorial request failed (${response.status})`);
  return await response.json() as T;
}

async function fetchEditorial<T>(path: string): Promise<T | null> {
  return loadEditorial<T>(path).catch(() => null);
}

const loadStorefront = cache(() => loadEditorial<Storefront>("storefront/"));
export const getStorefront = cache(() => loadStorefront().catch(() => null));

/**
 * For the cached home page. A failed refresh throws, so Next.js keeps showing the last good page
 * during an outage instead of caching an empty one. The build may run without the API.
 */
export async function getStorefrontForCachedPage(): Promise<Storefront | null> {
  const cached = process.env.NODE_ENV === "production" && process.env.NEXT_PHASE !== "phase-production-build";
  return cached ? loadStorefront() : getStorefront();
}
export const getServices = cache(() => fetchEditorial<ServicesContent>("services/"));
export const getEditorialPage = cache((slug: string) => fetchEditorial<EditorialContent>(`landing/${encodeURIComponent(slug)}/`));
export const getBlogPost = cache((slug: string) => fetchEditorial<EditorialContent>(`blog/${encodeURIComponent(slug)}/`));
/** The slugs of the policies that are published, or null when the API does not answer. */
export const getPublishedPolicies = cache(async (): Promise<string[] | null> => {
  try {
    const response = await fetch(`${getServerApiBase()}/cms/legal/`, {
      signal: AbortSignal.timeout(3500),
      next: { revalidate: 30 },
    });
    if (!response.ok) return null;
    return ((await response.json()) as { slug: string }[]).map((page) => page.slug);
  } catch {
    return null;
  }
});
/** The company as the seller details give it, for the footer. Null when the API does not answer. Cached, unlike getContact(). */
export const getCompany = cache(async (): Promise<AboutContactInfo | null> => {
  try {
    const response = await fetch(`${getServerApiBase()}/cms/about/`, {
      signal: AbortSignal.timeout(3500),
      next: { revalidate: 30 },
    });
    if (!response.ok) return null;
    return ((await response.json()) as { contact?: AboutContactInfo }).contact ?? null;
  } catch {
    return null;
  }
});
/** Open Graph and Twitter settings with the link-preview picture, if there is one. */
export function shareMetadata(home: Storefront | null) {
  const images = home?.shareImage ? [{ ...home.shareImage, url: editorialImageUrl(home.shareImage.url) }] : [];
  return {
    openGraph: { siteName: "AVN Nexora", type: "website" as const, images },
    twitter: { card: "summary_large_image" as const, images },
  };
}

export const getBlogIndex = cache(() => fetchEditorial<{
  items: { title: string; slug: string; intro: string; published_date: string }[];
}>("blog/"));

export function editorialImageUrl(source: string): string {
  if (!source.startsWith("/media/")) return source;
  const publicApi = process.env.NEXT_PUBLIC_API_URL;
  if (!publicApi || publicApi.startsWith("/")) return source;
  return new URL(source, publicApi).toString();
}
