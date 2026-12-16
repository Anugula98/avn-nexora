import type { Metadata } from "next";
import Link from "next/link";
import { priceWithGst } from "@/lib/price";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";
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
import { Breadcrumb } from "@/components/ui/breadcrumb";
import { buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { Table } from "@/components/ui/table";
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

  const specifications = product.grouped_specifications?.length
    ? product.grouped_specifications
    : product.attributes?.length ? [{ code: "all", name: "", attributes: product.attributes }] : [];
  const packed = [
    product.weight_grams ? { code: "weight", name: "Shipping weight", value: `${product.weight_grams.toLocaleString("en-IN")} g`, unit: "" } : null,
    product.dimensions_cm ? { code: "size", name: "Package size (cm)", value: product.dimensions_cm, unit: "" } : null,
  ].filter((row) => row !== null);
  const groups = packed.length ? [...specifications, { code: "packing", name: "Packing", attributes: packed }] : specifications;
  const documents = [
    { label: "Technical datasheet", url: product.datasheet_url },
    { label: "User manual", url: product.user_manual_url },
  ].filter((item) => item.url);
  const youTube = product.video_url && /youtube\.com\/watch\?v=|youtu\.be\//.test(product.video_url);

  return (
    <div className="space-y-10">
      <div className="space-y-2">
        <Breadcrumb items={[
          { label: "Home", href: "/" }, { label: "Shop", href: "/shop" },
          { label: product.category_name, href: `/categories/${product.category_slug}` }, { label: product.name },
        ]} />
        <ProductInteractive product={product} />
      </div>

      {(product.description || !!product.highlights?.length) && (
        <Section title="Description">
          <div className="grid gap-x-12 gap-y-6 lg:grid-cols-2">
            {product.description && <p className="max-w-prose whitespace-pre-line leading-relaxed text-muted-foreground">{product.description}</p>}
            {!!product.highlights?.length && (
              <ul className="grid content-start gap-3">
                {product.highlights.map((text, index) => (
                  <li key={index} className="flex items-start gap-3">
                    <icons.done size={20} className="mt-0.5 shrink-0 text-success" aria-hidden="true" /> <span>{text}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Section>
      )}

      {!!groups.length && (
        <Section title="Specifications">
          <div className="grid items-start gap-6 lg:grid-cols-2">
            {groups.map((group) => (
              <div key={group.code} className="min-w-0 space-y-2">
                {group.name && groups.length > 1 && <h3 className="text-lg font-bold">{group.name}</h3>}
                <Table label={group.name || "Specifications"}>
                  <tbody>
                    {group.attributes.map((item) => (
                      <tr key={item.code}>
                        <th scope="row" className="w-2/5 align-top">{item.name}</th>
                        <td className="break-words text-muted-foreground">{item.value} {item.unit}</td>
                      </tr>
                    ))}
                  </tbody>
                </Table>
              </div>
            ))}
          </div>
        </Section>
      )}

      {(!!documents.length || product.video_url) && (
        <Section title={product.video_url ? "Documents and video" : "Documents"}>
          {!!documents.length && (
            <div className="flex flex-wrap gap-3">
              {documents.map((item) => (
                <a key={item.label} href={item.url} target="_blank" rel="noopener noreferrer" className={buttonVariants({ variant: "outline" })}>
                  {item.label}<span className="sr-only"> (opens in a new tab)</span>
                </a>
              ))}
            </div>
          )}
          {product.video_url && (youTube ? (
            <div className="aspect-video w-full max-w-3xl overflow-hidden rounded-xl border border-border">
              <iframe
                src={product.video_url.replace("watch?v=", "embed/").replace("youtu.be/", "www.youtube.com/embed/")}
                title={`${product.name} demo video`} loading="lazy" className="h-full w-full" allowFullScreen
              />
            </div>
          ) : (
            <a href={product.video_url} target="_blank" rel="noopener noreferrer" className="font-semibold text-primary underline">
              Watch the product video
            </a>
          ))}
        </Section>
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
      {!!product.compatible_with?.length && !compatibility && (
        <Section title="Fits with">
          <ul className="grid gap-3">
            {product.compatible_with.map((item) => (
              <li key={item.target_id} className="flex flex-wrap items-center justify-between gap-x-4 rounded-lg border border-border bg-surface p-4">
                <Link href={`/products/${item.target_slug}`} className="font-semibold text-primary hover:underline">{item.target_name}</Link>
                {item.notes && <span className="text-sm text-muted-foreground">{item.notes}</span>}
              </li>
            ))}
          </ul>
        </Section>
      )}
      {!!related.length && (
        <Section title="Related products">
          <div className="grid grid-cols-2 gap-x-3 gap-y-8 sm:gap-x-4 lg:grid-cols-4">
            {related.map((item) => <ProductCard key={item.id} product={item} compact />)}
          </div>
        </Section>
      )}
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }}
      />
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-5 border-t border-border pt-8">
      <h2 className="text-2xl font-bold">{title}</h2>
      {children}
    </section>
  );
}
