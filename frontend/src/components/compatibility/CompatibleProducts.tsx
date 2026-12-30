import Link from "next/link";
import { FallbackImage } from "@/components/media/FallbackImage";
import { icons } from "@/components/ui/icons";
import { formatPrice, gstSuffix, priceWithGst } from "@/lib/price";
import { resolvePublicBackendUrl } from "@/services/api";
import type { CompatibleProductItem } from "@/services/catalog";
import { CompatibilityStatus } from "./CompatibilityStatus";

export function CompatibleProducts({ title, items, emptyHint }: {
  title: string;
  items: CompatibleProductItem[];
  emptyHint?: string;
}) {
  if (!items.length && !emptyHint) return null;
  return (
    <section className="space-y-5 border-t border-border pt-8">
      <h2 className="text-2xl font-bold">{title}</h2>
      {items.length === 0 ? <p className="text-muted-foreground">{emptyHint}</p> : (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {items.map((item) => (
            <li key={`${item.id}-${item.relationship}`}>
              <Link
                href={`/products/${item.slug}`}
                className="flex h-full gap-4 rounded-lg border border-border bg-surface p-4 hover:border-primary"
              >
                <span className="grid size-16 shrink-0 place-items-center overflow-hidden rounded-md bg-muted text-muted-foreground">
                  {item.image_url ? (
                    <FallbackImage
                      src={resolvePublicBackendUrl(item.image_url)} alt="" loading="lazy" className="h-full w-full object-contain"
                      fallback={<icons.noImage size={20} aria-hidden="true" />}
                    />
                  ) : <icons.noImage size={20} aria-hidden="true" />}
                </span>
                <span className="min-w-0 space-y-1 text-sm">
                  <span className="block text-base font-semibold">{item.name}</span>
                  <span className="block text-muted-foreground">{item.brand_name}</span>
                  <span className="block"><b className="font-semibold">{formatPrice(priceWithGst(item.min_price_inr, item.gst_rate))}</b><span className="text-muted-foreground">{gstSuffix(item.gst_rate)}</span></span>
                  <CompatibilityStatus status={item.compatibility_status} isVerified={item.is_verified} source={item.verification_source} />
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function CompatibleMaterials({ items }: { items: CompatibleProductItem[] }) {
  return <CompatibleProducts title="Materials that fit" items={items} />;
}

export function CompatibleAccessories({ items }: { items: CompatibleProductItem[] }) {
  return <CompatibleProducts title="Accessories that fit" items={items} />;
}

export function CompatibleSpareParts({ items }: { items: CompatibleProductItem[] }) {
  return <CompatibleProducts title="Spare parts that fit" items={items} />;
}
