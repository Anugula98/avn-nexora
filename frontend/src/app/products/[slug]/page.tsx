import type { Metadata } from "next";
import Link from "next/link";
import { priceWithGst } from "@/lib/price";
import { featuresOf, printSettings } from "@/lib/productDetails";
import { goesWith, pickSuggestions } from "@/lib/suggestions";
import { cn } from "@/lib/utils";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";
import { BuyBar } from "@/components/catalog/BuyBar";
import { PrintSettings } from "@/components/catalog/PrintSettings";
import { ProductChoice } from "@/components/catalog/ProductChoice";
import { ProductDescription } from "@/components/catalog/ProductDescription";
import { ProductInteractive } from "@/components/catalog/ProductInteractive";
import { ProductRow } from "@/components/catalog/ProductRow";
import { ProductQuestions } from "@/components/catalog/ProductQuestions";
import { ProductReviews } from "@/components/catalog/ProductReviews";
import { KeyFacts, KeyFeatures, PrinterFit } from "@/components/catalog/ProductSections";
import { RecentlyViewed } from "@/components/catalog/RecentlyViewed";
import { SectionLinks } from "@/components/catalog/SectionLinks";
import { SpecTables } from "@/components/catalog/SpecTables";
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
import {
  fetchProductBySlug,
  fetchProductCompatibilityBundle,
  fetchProducts,
  PRODUCT_PAGE_CACHE,
  type Product,
} from "@/services/catalog";
import { fetchProductQuestions, fetchProductReviews } from "@/services/reviews";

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
  const [{ related, more }, compatibility, reviews, questions, printers] = await Promise.all([
    suggestionsFor(product),
    fetchProductCompatibilityBundle(slug, PRODUCT_PAGE_CACHE).catch(() => null),
    fetchProductReviews(slug, PRODUCT_PAGE_CACHE),
    fetchProductQuestions(slug, PRODUCT_PAGE_CACHE),
    needsPrinterSelector
      ? fetchProducts({ product_type: "printer" }, PRODUCT_PAGE_CACHE).then(
          (result) => result.results.map((p) => ({ slug: p.slug, name: p.name })),
          () => []
        )
      : Promise.resolve([]),
  ]);
  const siteUrl = process.env.NEXT_PUBLIC_SITE_URL || "http://localhost";
  const address = new URL(`/products/${product.slug}`, siteUrl).toString();
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Product",
    name: product.name,
    description: product.short_description || product.description || product.name,
    brand: { "@type": "Brand", name: product.brand_name },
    sku: product.variants[0]?.sku,
    image: product.media.length
      ? product.media.map((item) => item.image_url)
      : product.image_url
        ? [product.image_url]
        : [],
    // Only what real buyers wrote: a rating that is not on the page breaks Google's rules.
    ...(reviews?.summary.average != null && {
      aggregateRating: {
        "@type": "AggregateRating", ratingValue: reviews.summary.average, reviewCount: reviews.summary.count, bestRating: 5, worstRating: 1,
      },
    }),
    offers: product.variants.map((variant) => ({
      "@type": "Offer",
      sku: variant.sku,
      name: variant.title,
      url: `${address}?sku=${encodeURIComponent(variant.sku)}`,
      priceCurrency: "INR",
      price: priceWithGst(variant.price_inr, variant.gst_rate).toFixed(2),
      availability: variant.stock_status === "in_stock" ? "https://schema.org/InStock" : "https://schema.org/OutOfStock",
    })),
  };

  const settings = printSettings(product);
  const fit = product.printer_fit ?? [];
  const hasDescription = Boolean(product.description?.trim());
  const { features } = featuresOf(product);
  const sections = [
    features.length > 0 && { id: "key-features", label: "Key features" },
    hasDescription && { id: "description", label: "Description" },
    fit.length > 0 && { id: "printer-fit", label: "Printer fit" },
    settings.length > 0 && { id: "print-settings", label: "Print settings" },
    { id: "specifications", label: "Specifications" },
    { id: "reviews", label: "Reviews" },
    { id: "questions", label: "Questions" },
  ].filter((item) => item !== false);
  const documents = [
    { label: "Technical datasheet", url: product.datasheet_url },
    { label: "User manual", url: product.user_manual_url },
  ].filter((item) => item.url);
  const youTube = product.video_url && /youtube\.com\/watch\?v=|youtu\.be\//.test(product.video_url);

  return (
    <ProductChoice key={product.id} product={product}>
      {/* The page starts and ends closer to the header and footer than other pages. */}
      <div className="-mb-8 -mt-6 wide:mb-0">
        <Breadcrumb parents items={[
          { label: "Home", href: "/" }, { label: "Shop", href: "/shop" },
          { label: product.category_name, href: `/categories/${product.category_slug}` },
        ]} />
        <ProductInteractive product={product} rating={reviews?.summary} />
        <KeyFacts facts={product.key_facts} />
        <SectionLinks items={sections} />
        {features.length > 0 && <KeyFeatures lines={features} />}
        {(hasDescription || fit.length > 0) && (
          <div className={cn("mt-5 grid gap-5", hasDescription && fit.length > 0 && "wide:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]")}>
            {hasDescription && <ProductDescription />}
            {fit.length > 0 && <PrinterFit lines={fit} />}
          </div>
        )}
        {settings.length > 0 && <PrintSettings name={product.name} settings={settings} />}
        <SpecTables />

        <div className="mt-10 space-y-10 empty:hidden">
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
        </div>

        <ProductReviews slug={product.slug} first={reviews} />
        <ProductQuestions slug={product.slug} first={questions} />

        <div className="pb-12 wide:pb-10">
          <ProductRow id="related-title" title="Related products" products={related} viewAll={`/shop?product_type=${product.product_type}`} />
          <ProductRow id="more-title" title="You may also like" products={more} viewAll="/shop" />
          <RecentlyViewed slug={product.slug} />
        </div>
        <BuyBar />
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }}
        />
      </div>
    </ProductChoice>
  );
}

async function suggestionsFor(product: Product) {
  const find = (params: Parameters<typeof fetchProducts>[0]) =>
    fetchProducts(params, PRODUCT_PAGE_CACHE).then((page) => page.results, () => []);
  const [near, far, ...others] = await Promise.all([
    find({ category: product.category_slug, product_type: product.product_type }),
    find({ product_type: product.product_type }),
    ...(goesWith[product.product_type] ?? []).map((kind) => find({ product_type: kind })),
  ]);
  return pickSuggestions(product, [...near, ...far], others);
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-5 border-t border-border pt-8">
      <h2 className="text-2xl font-bold">{title}</h2>
      {children}
    </section>
  );
}
