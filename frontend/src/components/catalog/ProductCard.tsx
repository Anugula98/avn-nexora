import Link from "next/link";
import { Card } from "@/components/ui/card";
import type { Product } from "@/services/catalog";

export function ProductCard({ product }: { product: Product }) {
  const firstVariant = product.variants[0];
  const anyInStock = product.variants.some((v) => v.stock_status === "in_stock");
  const primaryImage = product.media.find((m) => m.is_primary) || product.media[0];
  const swatches = product.variants.filter((v) => v.colour_hex);

  return (
    <Card className="flex flex-col justify-between p-4 transition-colors hover:border-primary/60">
      <div>
        <Link href={`/products/${product.slug}`} className="block">
          <div className="mb-3 flex h-44 items-center justify-center overflow-hidden rounded-md bg-muted">
            {primaryImage ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={primaryImage.thumb_url || primaryImage.image_url}
                alt={primaryImage.alt_text || product.name}
                className="h-full w-full object-cover"
              />
            ) : (
              <span className="text-xs uppercase tracking-wider text-muted-foreground">
                {product.product_type.replace("_", " ")}
              </span>
            )}
          </div>
          <p className="text-xs font-medium text-muted-foreground">
            {product.brand_name} • {product.category_name}
          </p>
          <h3 className="mt-1 text-base font-bold text-foreground line-clamp-2">{product.name}</h3>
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

      <div className="mt-4 flex items-center justify-between border-t border-border pt-3">
        <span className="text-base font-bold text-foreground">
          {firstVariant ? `₹${firstVariant.price_inr}` : "—"}
        </span>
        <span
          className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
            anyInStock
              ? "bg-primary/15 text-primary"
              : "bg-muted text-muted-foreground"
          }`}
        >
          {anyInStock ? "In Stock" : "Out of Stock"}
        </span>
      </div>
    </Card>
  );
}
