import type { MetadataRoute } from "next";
import { fetchCategories, fetchProducts } from "@/services/catalog";

export const dynamic = "force-dynamic";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const siteUrl = process.env.NEXT_PUBLIC_SITE_URL?.replace(/\/$/, "") || "http://localhost";
  const staticRoutes = ["", "/shop", "/search", "/compare", "/login", "/register"].map((p) => ({
    url: `${siteUrl}${p}`,
    lastModified: new Date(),
  }));

  const [categories, products] = await Promise.all([
    fetchCategories().catch(() => []),
    fetchProducts().catch(() => ({ results: [] })),
  ]);

  const catRoutes = categories.map((c) => ({
    url: `${siteUrl}/categories/${c.slug}`,
    lastModified: new Date(),
  }));

  const prodRoutes = products.results.map((p) => ({
    url: `${siteUrl}/products/${p.slug}`,
    lastModified: new Date(),
  }));

  return [...staticRoutes, ...catRoutes, ...prodRoutes];
}
