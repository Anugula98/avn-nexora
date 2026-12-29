import Link from "next/link";
import type { ReactNode } from "react";
import type { Product } from "@/services/catalog";
import { ProductCard } from "./ProductCard";

/** A bar with a heading, joined to what stands below it. */
export function RowSection({ id, title, viewAll, children }: { id: string; title: string; viewAll?: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="min-w-0 bg-surface">
      <div className="flex min-h-16 items-center justify-between gap-4 border-b border-border bg-gradient-to-r from-selected to-surface px-4 wide:px-6">
        <h2 id={id} className="text-[1.375rem] font-bold leading-tight tracking-[-0.02em]">{title}</h2>
        {viewAll && (
          <Link href={viewAll} className="whitespace-nowrap py-2.5 font-semibold text-primary hover:underline">
            View all<span className="sr-only">: {title}</span>
          </Link>
        )}
      </div>
      {children}
    </section>
  );
}

/** Product cards in lines of four; on a phone they scroll sideways. */
export function ProductRow({ id, title, products, viewAll }: {
  id: string;
  title: string;
  products: Product[];
  viewAll?: string;
}) {
  if (!products.length) return null;
  return (
    <RowSection id={id} title={title} viewAll={viewAll}>
      <div className="related-products">
        {products.map((item) => <ProductCard key={item.id} product={item} simple />)}
      </div>
    </RowSection>
  );
}
