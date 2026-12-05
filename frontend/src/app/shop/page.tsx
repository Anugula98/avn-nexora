import type { Metadata } from "next";
import Link from "next/link";
import { ProductCard } from "@/components/catalog/ProductCard";
import { fetchBrands, fetchCategories, fetchProducts } from "@/services/catalog";

export const metadata: Metadata = {
  title: "Shop 3D Printers, Filaments & Parts | AVN Nexora",
  description: "Browse 3D printers, scanners, filaments, resins, accessories, and spare parts.",
  alternates: { canonical: "/shop" },
};

export const dynamic = "force-dynamic";

export default async function ShopPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | undefined>>;
}) {
  const params = await searchParams;
  const [data, categories, brands] = await Promise.all([
    fetchProducts(params),
    fetchCategories(),
    fetchBrands(),
  ]);

  return (
    <div className="space-y-6 py-4">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">Catalog</h1>
          <p className="text-sm text-muted-foreground">
            {data.count} product{data.count === 1 ? "" : "s"} available
          </p>
        </div>
        <Link href="/search" className="text-sm font-semibold text-primary hover:underline">
          Advanced Search &amp; Filters →
        </Link>
      </div>

      <div className="flex flex-wrap gap-2">
        <Link
          href="/shop"
          className={`rounded-full border px-3 py-1 text-xs font-semibold ${
            !params.product_type ? "border-primary text-primary" : "border-border text-muted-foreground"
          }`}
        >
          All
        </Link>
        {[
          ["printer", "Printers"],
          ["scanner", "Scanners"],
          ["filament", "Filaments"],
          ["resin", "Resins"],
          ["accessory", "Accessories"],
          ["spare_part", "Spare Parts"],
        ].map(([val, label]) => (
          <Link
            key={val}
            href={`/shop?product_type=${val}`}
            className={`rounded-full border px-3 py-1 text-xs font-semibold ${
              params.product_type === val
                ? "border-primary text-primary"
                : "border-border text-muted-foreground"
            }`}
          >
            {label}
          </Link>
        ))}
      </div>

      {categories.length > 0 && (
        <div className="flex flex-wrap gap-3 text-xs text-muted-foreground">
          <span className="font-semibold text-foreground">Categories:</span>
          {categories.map((c) => (
            <Link key={c.id} href={`/categories/${c.slug}`} className="hover:text-primary underline">
              {c.name}
            </Link>
          ))}
          {brands.length > 0 && (
            <>
              <span className="font-semibold text-foreground ml-4">Brands:</span>
              {brands.map((b) => (
                <Link key={b.id} href={`/shop?brand=${b.slug}`} className="hover:text-primary underline">
                  {b.name}
                </Link>
              ))}
            </>
          )}
        </div>
      )}

      {data.results.length === 0 ? (
        <p className="rounded-lg border border-border bg-surface p-8 text-center text-sm text-muted-foreground">
          No products match the selected filters.
        </p>
      ) : (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {data.results.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      )}
    </div>
  );
}
