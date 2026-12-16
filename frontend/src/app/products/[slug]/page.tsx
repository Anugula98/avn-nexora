import type { Metadata } from "next";
import Link from "next/link";
import { priceWithGst } from "@/lib/price";
import { warrantyText } from "@/lib/warranty";
import { notFound } from "next/navigation";
import { ProductInteractive } from "@/components/catalog/ProductInteractive";
import { ProductCard } from "@/components/catalog/ProductCard";
import {
  CompatibleAccessories,
  CompatibleMaterials,
  CompatibleSpareParts,
} from "@/components/compatibility/CompatibleProducts";
import { FrequentlyBoughtTogether } from "@/components/compatibility/FrequentlyBoughtTogether";
import { PrinterCompatibilitySelector } from "@/components/compatibility/PrinterCompatibilitySelector";
import { ProductCompatibilityTable } from "@/components/compatibility/ProductCompatibilityTable";
import {
  fetchProductBySlug,
  fetchProductCompatibilityBundle,
  fetchProducts,
  PRODUCT_PAGE_CACHE,
} from "@/services/catalog";

// Built on the first visit and then reused, so most visitors get a cached page.
// Price and stock are refreshed in the browser (useLiveStock).
export const revalidate = 60;

export function generateStaticParams() {
  return [];
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const product = await fetchProductBySlug(slug, PRODUCT_PAGE_CACHE);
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
  const product = await fetchProductBySlug(slug, PRODUCT_PAGE_CACHE);
  if (!product) notFound();

  const needsPrinterSelector = ["filament", "resin", "accessory", "spare_part"].includes(
    product.product_type
  );
  const [related, compatibility, printers] = await Promise.all([
    fetchProducts({ category: product.category_slug, product_type: product.product_type }, PRODUCT_PAGE_CACHE).then(
      (result) => result.results.filter((item) => item.id !== product.id).slice(0, 4),
      () => []
    ),
    fetchProductCompatibilityBundle(slug, PRODUCT_PAGE_CACHE).catch(() => null),
    needsPrinterSelector
      ? fetchProducts({ product_type: "printer" }, PRODUCT_PAGE_CACHE).then(
          (result) => result.results.map((p) => ({ slug: p.slug, name: p.name })),
          () => []
        )
      : Promise.resolve([]),
  ]);
  const firstVar = product.variants[0];
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Product",
    name: product.name,
    description: product.short_description || product.description || product.name,
    brand: { "@type": "Brand", name: product.brand_name },
    sku: firstVar?.sku,
    image: product.media.length
      ? product.media.map((item) => item.image_url)
      : product.image_url
        ? [product.image_url]
        : [],
    offers: firstVar
      ? {
          "@type": "Offer",
          priceCurrency: "INR",
          price: priceWithGst(firstVar.price_inr, firstVar.gst_rate).toFixed(2),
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

      {product.highlights && product.highlights.length > 0 && (
        <section className="space-y-3 border-t border-border pt-6">
          <h2 className="text-xl font-bold">Key Highlights</h2>
          <ul className="grid gap-2 sm:grid-cols-2 text-sm text-muted-foreground">
            {product.highlights.map((bullet, idx) => (
              <li key={idx} className="flex items-start gap-2 rounded-md border border-border bg-surface p-3">
                <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-primary" aria-hidden="true" />
                <span>{bullet}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {(product.datasheet_url ||
        product.user_manual_url ||
        product.video_url ||
        product.warranty_months !== undefined ||
        product.lead_time_days !== undefined ||
        product.min_order_quantity !== undefined ||
        product.weight_grams ||
        product.dimensions_cm) && (
        <section className="space-y-4 border-t border-border pt-6">
          <h2 className="text-xl font-bold">Resources, Warranty &amp; Fulfilment</h2>
          <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-4 text-sm">
            {product.warranty_months !== undefined && (
              <div className="rounded-md border border-border bg-surface p-3">
                <p className="text-xs text-muted-foreground">Warranty</p>
                <p className="font-semibold text-foreground">{warrantyText(product.warranty_months)}</p>
              </div>
            )}
            {product.lead_time_days !== undefined && (
              <div className="rounded-md border border-border bg-surface p-3">
                <p className="text-xs text-muted-foreground">Dispatch Lead Time</p>
                <p className="font-semibold text-foreground">{product.lead_time_days} business days</p>
              </div>
            )}
            {product.min_order_quantity !== undefined && (
              <div className="rounded-md border border-border bg-surface p-3">
                <p className="text-xs text-muted-foreground">Minimum Order Qty</p>
                <p className="font-semibold text-foreground">{product.min_order_quantity}</p>
              </div>
            )}
            {(product.weight_grams || product.dimensions_cm) && (
              <div className="rounded-md border border-border bg-surface p-3">
                <p className="text-xs text-muted-foreground">Shipping Dimensions</p>
                <p className="font-semibold text-foreground">
                  {[
                    product.weight_grams ? `${product.weight_grams} g` : "",
                    product.dimensions_cm || "",
                  ]
                    .filter(Boolean)
                    .join(" • ")}
                </p>
              </div>
            )}
          </div>
          {(product.datasheet_url || product.user_manual_url) && (
            <div className="flex flex-wrap gap-3">
              {product.datasheet_url && (
                <a
                  href={product.datasheet_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center rounded-md border border-border bg-surface px-4 py-2 text-sm font-semibold text-primary hover:border-primary"
                >
                  Download Technical Datasheet
                </a>
              )}
              {product.user_manual_url && (
                <a
                  href={product.user_manual_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center rounded-md border border-border bg-surface px-4 py-2 text-sm font-semibold text-primary hover:border-primary"
                >
                  Download User Manual
                </a>
              )}
            </div>
          )}
          {product.video_url && (
            <div className="space-y-2">
              <h3 className="text-base font-semibold">Product Demo</h3>
              {/youtube\.com\/watch\?v=|youtu\.be\//.test(product.video_url) ? (
                <div className="aspect-video w-full max-w-2xl overflow-hidden rounded-lg border border-border">
                  <iframe
                    src={product.video_url
                      .replace("watch?v=", "embed/")
                      .replace("youtu.be/", "www.youtube.com/embed/")}
                    title={`${product.name} demo video`}
                    className="h-full w-full"
                    allowFullScreen
                  />
                </div>
              ) : (
                <a
                  href={product.video_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm font-semibold text-primary underline"
                >
                  Watch product demo video
                </a>
              )}
            </div>
          )}
        </section>
      )}

      {product.description && (
        <section className="space-y-2 border-t border-border pt-6">
          <h2 className="text-xl font-bold">Overview</h2>
          <p className="text-sm text-muted-foreground whitespace-pre-line">{product.description}</p>
        </section>
      )}

      {product.grouped_specifications && product.grouped_specifications.length > 0 ? (
        <section className="space-y-4 border-t border-border pt-6">
          <h2 className="text-xl font-bold">Technical Specifications</h2>
          <div className="grid gap-4 md:grid-cols-2">
            {product.grouped_specifications.map((group) => (
              <div key={group.code} className="overflow-hidden rounded-lg border border-border">
                <h3 className="border-b border-border bg-muted px-4 py-2.5 text-sm font-bold text-foreground">
                  {group.name}
                </h3>
                <table className="w-full text-left text-sm">
                  <tbody>
                    {group.attributes.map((attr) => (
                      <tr key={attr.code} className="border-b border-border last:border-b-0">
                        <th className="w-2/5 bg-muted/40 px-4 py-2 font-medium text-foreground">
                          {attr.name}
                        </th>
                        <td className="px-4 py-2 text-muted-foreground">
                          {attr.value} {attr.unit}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
          </div>
        </section>
      ) : (
        product.attributes &&
        product.attributes.length > 0 && (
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
        )
      )}

      {needsPrinterSelector && (
        <PrinterCompatibilitySelector productSlug={product.slug} printers={printers} />
      )}
      {compatibility && (
        <>
          <CompatibleMaterials items={compatibility.materials} />
          <CompatibleAccessories items={compatibility.accessories} />
          <CompatibleSpareParts items={compatibility.spare_parts} />
          <FrequentlyBoughtTogether items={compatibility.verified_compatible} />
          <ProductCompatibilityTable bundle={compatibility} />
        </>
      )}
      {product.compatible_with && product.compatible_with.length > 0 && !compatibility && (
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
