import type { MetadataRoute } from "next";
import { apiUrl } from "@/services/api";
import { fetchCategories, fetchProducts } from "@/services/catalog";

export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const siteUrl = process.env.NEXT_PUBLIC_SITE_URL?.replace(/\/$/, "") || "http://localhost";
  const apiBase =
    process.env.INTERNAL_API_URL?.replace(/\/$/, "") ||
    process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
    "http://localhost/api/v1";

  const staticRoutes = [
    "",
    "/shop",
    "/search",
    "/compare",
    "/services",
    "/custom-print",
    "/b2b",
    "/about",
    "/support",
    "/seller-information",
    "/login",
    "/register",
  ].map((p) => ({
    url: `${siteUrl}${p}`,
    lastModified: new Date(),
  }));

  const [categories, products, cmsData] = await Promise.all([
    fetchCategories().catch(() => []),
    fetchProducts().catch(() => ({ results: [] })),
    fetch(apiUrl(apiBase, "/cms/sitemap/"), { next: { revalidate: 60 } })
      .then((r) => (r.ok ? r.json() : { entries: [] }))
      .catch(() => ({ entries: [] })),
  ]);

  const catRoutes = categories.map((c) => ({
    url: `${siteUrl}/categories/${c.slug}`,
    lastModified: new Date(),
  }));

  const prodRoutes = products.results.map((p) => ({
    url: `${siteUrl}/products/${p.slug}`,
    lastModified: new Date(),
  }));

  const cmsEntries: Array<{ loc: string; lastmod?: string }> = Array.isArray(cmsData?.entries)
    ? cmsData.entries
    : [];
  const cmsRoutes = cmsEntries.map((entry) => ({
    url: entry.loc.startsWith("http") ? entry.loc : `${siteUrl}${entry.loc}`,
    lastModified: entry.lastmod ? new Date(entry.lastmod) : new Date(),
  }));

  return [...staticRoutes, ...catRoutes, ...prodRoutes, ...cmsRoutes];
}
