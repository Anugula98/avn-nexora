import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ProductInteractive } from "@/components/catalog/ProductInteractive";
import { ProductCard } from "@/components/catalog/ProductCard";
import { fetchProductBySlug, fetchProducts } from "@/services/catalog";

export const dynamic = "force-dynamic";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const product = await fetchProductBySlug(slug);
  if (!product) return { title: "Product Not Found | AVN Nexora" };
  return {
    title: product.meta_title || `${product.name} | AVN Nexora`,
    description: product.meta_description || product.short_description,
    alternates: { canonical: `/products/${slug}` },
  };
}

export default async function ProductDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const product = await fetchProductBySlug(slug);
  if (!product) notFound();

  const related = await fetchProducts({ category: product.category_slug, product_type: product.product_type })
    .then((result) => result.results.filter((item) => item.id !== product.id).slice(0, 4), () => []);
  const firstVar = product.variants[0];
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Product",
    name: product.name,
    description: product.short_description || product.description || product.name,
    brand: { "@type": "Brand", name: product.brand_name },
    sku: firstVar?.sku,
    image: product.media.map((item) => item.image_url),
    offers: firstVar
      ? {
          "@type": "Offer",
          priceCurrency: "INR",
          price: firstVar.price_inr,
          availability:
            firstVar.stock_status === "in_stock"
              ? "https://schema.org/InStock"
              : "https://schema.org/OutOfStock",
        }
      : undefined,
  };

  return (
    <div className="space-y-10 py-4">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }}
      />
      <nav aria-label="Breadcrumb" className="text-xs text-muted-foreground">
        <Link href="/shop" className="hover:text-primary">
          Shop
        </Link>{" "}
        /{" "}
        <Link href={`/categories/${product.category_slug}`} className="hover:text-primary">
          {product.category_name}
        </Link>{" "}
        / <span className="text-foreground">{product.name}</span>
      </nav>

      <ProductInteractive product={product} />

      {product.description && (
        <section className="space-y-2 border-t border-border pt-6">
          <h2 className="text-xl font-bold">Overview</h2>
          <p className="text-sm text-muted-foreground whitespace-pre-line">{product.description}</p>
        </section>
      )}

      {product.attributes && product.attributes.length > 0 && (
        <section className="space-y-3 border-t border-border pt-6">
          <h2 className="text-xl font-bold">Technical Specifications</h2>
          <div className="overflow-hidden rounded-lg border border-border">
            <table className="w-full text-left text-sm">
              <tbody>
                {product.attributes.map((attr) => (
                  <tr key={attr.code} className="border-b border-border last:border-b-0">
                    <th className="w-1/3 bg-muted px-4 py-2.5 font-semibold text-foreground">
                      {attr.name}
                    </th>
                    <td className="px-4 py-2.5 text-muted-foreground">
                      {attr.value} {attr.unit}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {product.compatible_with && product.compatible_with.length > 0 && (
        <section className="space-y-3 border-t border-border pt-6">
          <h2 className="text-xl font-bold">Compatible With</h2>
          <ul className="space-y-2 text-sm">
            {product.compatible_with.map((item) => (
              <li key={item.target_id} className="flex items-center justify-between rounded border border-border p-3">
                <Link href={`/products/${item.target_slug}`} className="font-semibold text-primary hover:underline">
                  {item.target_name}
                </Link>
                {item.notes && <span className="text-muted-foreground">{item.notes}</span>}
              </li>
            ))}
          </ul>
        </section>
      )}
      {!!related.length && (
        <section className="space-y-4 border-t border-border pt-6" aria-labelledby="related-products">
          <h2 id="related-products" className="text-2xl font-bold">Related products</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {related.map((item) => <ProductCard key={item.id} product={item} />)}
          </div>
        </section>
      )}
    </div>
  );
}
