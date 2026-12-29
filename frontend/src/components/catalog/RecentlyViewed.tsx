"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { FallbackImage } from "@/components/media/FallbackImage";
import { icons } from "@/components/ui/icons";
import { Price } from "@/components/ui/price";
import { fetchProductBySlug, type Product } from "@/services/catalog";
import { mapProduct } from "./mapProduct";
import { MaterialView } from "./MaterialView";
import { RowSection } from "./ProductRow";

const STORED = "avn-viewed";
const SHOWN = 4;

function readSlugs(): string[] {
  try {
    const stored: unknown = JSON.parse(window.sessionStorage.getItem(STORED) ?? "[]");
    return Array.isArray(stored) ? stored.filter((slug): slug is string => typeof slug === "string") : [];
  } catch {
    return []; // private mode, or a value that is not ours
  }
}

/** The products opened before this one. The list is kept in this browser tab only, until it closes. */
export function RecentlyViewed({ slug }: { slug: string }) {
  const [products, setProducts] = useState<Product[]>([]);

  useEffect(() => {
    let active = true;
    const earlier = readSlugs().filter((item) => item !== slug).slice(0, SHOWN);
    try {
      window.sessionStorage.setItem(STORED, JSON.stringify([slug, ...earlier]));
    } catch { /* private mode: no list */ }
    // Asked again, so that prices and stock are current. A product that is gone is left out.
    void Promise.all(earlier.map((item) => fetchProductBySlug(item).catch(() => null))).then((found) => {
      if (active) setProducts(found.filter((item) => item !== null));
    });
    return () => { active = false; };
  }, [slug]);

  if (!products.length) return null;
  return (
    <RowSection id="viewed-title" title="Recently viewed">
      <ul className="flex flex-wrap gap-px bg-border">
        {products.map((product) => <Viewed key={product.id} product={product} />)}
      </ul>
    </RowSection>
  );
}

function Viewed({ product }: { product: Product }) {
  const card = mapProduct(product);
  const look = card.variants.find((variant) => variant.inStock) ?? card.variants[0];
  const prices = card.variants.map((variant) => variant.price);
  const cheapest = card.variants.find((variant) => variant.price === Math.min(...prices));
  return (
    <li className="relative flex min-w-0 flex-[1_0_100%] items-center gap-4 bg-surface px-4 py-3.5 hover:bg-muted wide:basis-[calc(25%-1px)] wide:px-5">
      <span className="relative grid aspect-[8/7] w-24 shrink-0 place-items-center overflow-hidden rounded-md text-muted-foreground [background:var(--stage)]">
        {card.photo ? (
          <FallbackImage
            src={card.photo.src} srcSet={card.photo.srcSet} sizes="96px" alt="" loading="lazy" decoding="async"
            fallback={<icons.noImage size={20} aria-hidden="true" />}
            className={card.fillFrame ? "h-full w-full object-cover" : "h-full w-full object-contain p-1.5"}
          />
        ) : card.model ? <MaterialView card={card} variant={look} /> : <icons.noImage size={20} aria-hidden="true" />}
      </span>
      <div className="min-w-0">
        <h3 className="font-semibold leading-snug">
          <Link href={card.url} className="after:absolute after:inset-0 focus-visible:outline-none focus-visible:after:outline focus-visible:after:outline-2 focus-visible:after:-outline-offset-2 focus-visible:after:outline-primary">{card.title}</Link>
        </h3>
        {cheapest && <Price amount={cheapest.price} gstRate={cheapest.gstRate} from={new Set(prices).size > 1} />}
      </div>
    </li>
  );
}
