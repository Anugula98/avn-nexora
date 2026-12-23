"use client";

import { useEffect, useState } from "react";
import { fetchProductBySlug, type Product } from "@/services/catalog";
import { ProductRow } from "./ProductRow";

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

  return <ProductRow id="viewed-title" title="Recently viewed" products={products} />;
}
