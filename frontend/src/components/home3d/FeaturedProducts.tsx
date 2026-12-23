"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRail } from "@/components/banners/Rail";
import { ProductCard } from "@/components/catalog/ProductCard";
import type { Product } from "@/services/catalog";
import type { StorefrontLink } from "@/services/storefront";

/** Products in a row that scrolls sideways. The filters are the categories of these products. */
export function FeaturedProducts({ id, title, products, links }: {
  id: string;
  title: string;
  products: Product[];
  links: StorefrontLink[];
}) {
  const { list, onScroll, reset, arrows } = useRail("products");
  const [category, setCategory] = useState("");
  const categories = [...new Map(products.map((product) => [product.category_slug, product.category_name]))];
  const shown = category ? products.filter((product) => product.category_slug === category) : products;

  useEffect(reset, [category, reset]);

  return (
    <section className="store-width h3d-section" aria-labelledby={id}>
      <div className="h3d-section-head">
        <h2 id={id}>{title}</h2>
        {categories.length > 1 && (
          <div className="h3d-filters" role="group" aria-label="Filter products">
            {[["", "All"], ...categories].map(([slug, name]) => (
              <button key={slug} type="button" aria-pressed={slug === category} onClick={() => setCategory(slug)}>{name}</button>
            ))}
          </div>
        )}
        <div className="h3d-section-end">
          {links.map((link) => <Link key={link.href} href={link.href} className="h3d-text-link">{link.label}</Link>)}
          {arrows}
        </div>
      </div>
      {/* Three products fill the row by themselves. */}
      <ul className="h3d-products" ref={list} onScroll={onScroll} data-few={products.length < 4 || undefined}>
        {shown.map((product) => <li key={product.id}><ProductCard product={product} compact /></li>)}
      </ul>
    </section>
  );
}
