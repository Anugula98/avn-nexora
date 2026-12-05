import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ProductCard } from "@/components/catalog/ProductCard";
import { fetchCategories, fetchProducts } from "@/services/catalog";

export const dynamic = "force-dynamic";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const categories = await fetchCategories();
  const cat = categories.find((c) => c.slug === slug);
  if (!cat) return { title: "Category Not Found | AVN Nexora" };
  return {
    title: cat.meta_title || `${cat.name} | AVN Nexora`,
    description: cat.meta_description || cat.description || `Browse ${cat.name} on AVN Nexora.`,
    alternates: { canonical: `/categories/${slug}` },
  };
}

export default async function CategoryPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const [categories, data] = await Promise.all([
    fetchCategories(),
    fetchProducts({ category: slug }),
  ]);
  const category = categories.find((c) => c.slug === slug);
  if (!category) notFound();

  return (
    <div className="space-y-6 py-4">
      <div>
        <Link href="/shop" className="text-xs text-primary hover:underline">
          ← Back to Shop
        </Link>
        <h1 className="mt-2 text-3xl font-bold">{category.name}</h1>
        {category.description && (
          <p className="mt-1 text-sm text-muted-foreground">{category.description}</p>
        )}
      </div>

      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {data.results.map((product) => (
          <ProductCard key={product.id} product={product} />
        ))}
      </div>
    </div>
  );
}
