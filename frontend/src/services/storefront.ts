import { cache } from "react";
import { getServerApiBase, type Product } from "./catalog";

export interface StorefrontLink {
  label: string;
  href: string;
  description?: string;
  /** Set on category links only. */
  image_url?: string;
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

export interface Storefront {
  title: string;
  subtitle: string;
  description: string;
  seoTitle: string;
  seoDescription: string;
  /** Link-preview picture, set in Django admin. */
  shareImage?: { url: string; width: number; height: number; alt: string } | null;
  sections: StorefrontSection[];
  announcement: StorefrontLink[];
  navigation: StorefrontLink[];
  footer: StorefrontLink[];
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
export const getEditorialPage = cache((slug: string) => fetchEditorial<EditorialContent>(`landing/${encodeURIComponent(slug)}/`));
export const getBlogPost = cache((slug: string) => fetchEditorial<EditorialContent>(`blog/${encodeURIComponent(slug)}/`));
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
