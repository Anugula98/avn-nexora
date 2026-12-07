import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { CatalogListing, type CatalogParams } from "@/components/catalog/CatalogListing";
import { fetchCategories } from "@/services/catalog";

export const dynamic = "force-dynamic";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const category = (await fetchCategories()).find((item) => item.slug === slug);
  if (!category) return { title: "Category Not Found | AVN Nexora" };
  return {
    title: category.meta_title || `${category.name} | AVN Nexora`,
    description: category.meta_description || category.description || `Browse ${category.name} on AVN Nexora.`,
    alternates: { canonical: `/categories/${slug}` },
  };
}

export default async function CategoryPage({
  params, searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<CatalogParams>;
}) {
  const { slug } = await params;
  const category = (await fetchCategories()).find((item) => item.slug === slug);
  if (!category) notFound();
  return <CatalogListing route={`/categories/${slug}`} params={await searchParams} category={category} />;
}
