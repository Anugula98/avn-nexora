import Link from "next/link";
import { Package } from "lucide-react";
import { FallbackImage } from "@/components/media/FallbackImage";
import { Card } from "@/components/ui/card";
import type { Product } from "@/services/catalog";
import { resolvePublicBackendUrl } from "@/services/api";
import { discountFromMrp, formatInr, hasGst, priceWithGst } from "@/lib/price";
import { QuickProduct } from "./QuickProduct";

export function ProductCard({ product, list = false }: { product: Product; list?: boolean }) {
  const prices = product.variants.map((variant) => Number(variant.price_inr)).filter(Number.isFinite);
  const price = prices.length ? Math.min(...prices) : null;
  const priceLabel = price === null ? "Price unavailable" : formatInr(price);
  const lowestVariant = product.variants.find((v) => Number(v.price_inr) === price);
  const discountPct = lowestVariant
    ? discountFromMrp(lowestVariant.price_inr, lowestVariant.gst_rate, lowestVariant.mrp_inr)
    : 0;
  const mrpLabel = discountPct > 0 ? formatInr(Number(lowestVariant?.mrp_inr)) : null;
  const anyInStock = product.variants.some((v) => v.stock_status === "in_stock");
  const primaryImage = product.media.find((m) => m.is_primary) || product.media[0];
  const fallbackRaw = product.thumbnail_url || product.image_url || "";
  const fallbackImageUrl = fallbackRaw ? resolvePublicBackendUrl(fallbackRaw) : "";
  // Product shots show the whole item; lifestyle photos and finished prints fill the frame.
  const lifestyle =
    ["printed_product", "service"].includes(product.product_type) ||
    /lifestyle/i.test(`${primaryImage?.image_url ?? fallbackRaw} ${primaryImage?.alt_text ?? ""}`);
  const imageClass = `h-full w-full ${lifestyle ? "object-cover" : "object-contain p-3"}`;
  const noImage = <Package className="text-muted-foreground" size={34} aria-hidden="true" />;
  const swatches = product.variants.filter((v) => v.colour_hex);

  return (
    <Card className="flex flex-col justify-between overflow-hidden rounded-md p-3 transition-colors hover:border-primary/60">
      <div>
        <Link href={`/products/${product.slug}`} className={list ? "grid items-start gap-4 sm:grid-cols-[10rem_1fr]" : "block"}>
          <div className="relative mb-3 flex aspect-[4/3] items-center justify-center overflow-hidden rounded bg-muted">
            {primaryImage ? (
              <FallbackImage
                fallback={noImage}
                src={resolvePublicBackendUrl(primaryImage.medium_url || primaryImage.image_url)}
                srcSet={primaryImage.thumb_url && primaryImage.medium_url && primaryImage.thumb_url !== primaryImage.medium_url
                  ? `${resolvePublicBackendUrl(primaryImage.thumb_url)} 300w, ${resolvePublicBackendUrl(primaryImage.medium_url)} 800w` : undefined}
                sizes={list ? "160px" : "(max-width: 460px) 100vw, (max-width: 1200px) 40vw, 320px"}
                alt={primaryImage.alt_text || product.name}
                loading="lazy"
                decoding="async"
                className={imageClass}
              />
            ) : fallbackImageUrl ? (
              <FallbackImage
                fallback={noImage}
                src={fallbackImageUrl}
                alt={product.name}
                loading="lazy"
                decoding="async"
                className={imageClass}
              />
            ) : (
              noImage
            )}
            {discountPct > 0 && (
              <span className="absolute left-2 top-2 rounded bg-emerald-600 px-2 py-0.5 text-[11px] font-bold text-white">
                {discountPct}% OFF
              </span>
            )}
          </div>
          <div><p className="text-xs font-medium text-muted-foreground">
            {product.brand_name} • {product.category_name}
          </p>
          <h3 className="mt-1 text-base font-bold text-foreground line-clamp-2">{product.name}</h3></div>
        </Link>
        <p className="mt-1 text-xs text-muted-foreground line-clamp-2">
          {product.short_description}
        </p>

        {swatches.length > 0 && (
          <div className="mt-2 flex items-center gap-1.5" aria-label="Available colours">
            {swatches.map((v) => (
              <span
                key={v.id}
                title={v.colour}
                className="inline-block h-4 w-4 rounded-full border border-border"
                style={{ backgroundColor: v.colour_hex }}
              />
            ))}
          </div>
        )}
      </div>

      <div className="mt-4 flex items-center justify-between gap-2 border-t border-border pt-3">
        <div className="flex flex-wrap items-baseline gap-2">
          <span className="text-base font-bold text-foreground">
            {prices.some((value) => value !== price) ? "From " : ""}{priceLabel}
          </span>
          {hasGst(lowestVariant?.gst_rate) && <span className="text-xs text-muted-foreground">+ GST</span>}
          {mrpLabel && (
            <span className="text-xs text-muted-foreground">MRP <s>{mrpLabel}</s></span>
          )}
          {lowestVariant && hasGst(lowestVariant.gst_rate) && (
            <span className="w-full text-xs text-muted-foreground">
              {formatInr(priceWithGst(lowestVariant.price_inr, lowestVariant.gst_rate))} incl. GST
            </span>
          )}
        </div>
        <span
          className={`shrink-0 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
            anyInStock
              ? "bg-primary/15 text-primary"
              : "bg-muted text-muted-foreground"
          }`}
        >
          {anyInStock ? "In Stock" : "Out of Stock"}
        </span>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <QuickProduct slug={product.slug} name={product.name} />
        <Link href={`/compare?ids=${product.id}`} className="text-sm font-semibold text-primary hover:underline">Compare<span className="sr-only"> {product.name}</span></Link>
      </div>
    </Card>
  );
}
