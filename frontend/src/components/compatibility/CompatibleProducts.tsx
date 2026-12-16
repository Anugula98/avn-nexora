import React from "react";
import Link from "next/link";
import { gstSuffix } from "@/lib/price";
import type { CompatibleProductItem } from "@/services/catalog";
import { CompatibilityStatus } from "./CompatibilityStatus";

export function CompatibleProducts({
  title,
  items,
  emptyHint,
}: {
  title: string;
  items: CompatibleProductItem[];
  emptyHint?: string;
}) {
  if (!items.length && !emptyHint) return null;

  return (
    <section className="space-y-3 border-t border-border pt-6">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-xl font-bold">{title}</h2>
        <span className="text-xs text-muted-foreground">
          {items.length} {items.length === 1 ? "match" : "matches"}
        </span>
      </div>
      {items.length === 0 ? (
        <p className="text-sm text-muted-foreground">{emptyHint}</p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {items.map((item) => (
            <Link
              key={`${item.id}-${item.relationship}`}
              href={`/products/${item.slug}`}
              className="flex flex-col justify-between gap-2 rounded-lg border border-border bg-surface p-3 transition-colors hover:border-primary"
            >
              <div className="space-y-1">
                <CompatibilityStatus
                  status={item.compatibility_status}
                  isVerified={item.is_verified}
                  source={item.verification_source}
                />
                <p className="text-sm font-semibold text-foreground">{item.name}</p>
                <p className="text-xs text-muted-foreground">
                  {item.brand_name} • {item.relationship.replace(/_/g, " ")}
                </p>
              </div>
              <div className="flex items-center justify-between pt-1 text-xs">
                <span className="font-semibold text-primary">₹{item.min_price_inr}{gstSuffix(item.gst_rate)}</span>
                {item.verification_source && (
                  <span className="truncate max-w-[140px] text-muted-foreground">
                    {item.verification_source}
                  </span>
                )}
              </div>
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}

export function CompatibleMaterials({ items }: { items: CompatibleProductItem[] }) {
  return <CompatibleProducts title="Verified Compatible Materials" items={items} />;
}

export function CompatibleAccessories({ items }: { items: CompatibleProductItem[] }) {
  return <CompatibleProducts title="Verified Compatible Accessories" items={items} />;
}

export function CompatibleSpareParts({ items }: { items: CompatibleProductItem[] }) {
  return <CompatibleProducts title="Verified Spare Parts & Upgrades" items={items} />;
}
