import Link from "next/link";
import type { Product } from "@/services/catalog";
import { ProductCard } from "./ProductCard";

/** A heading with up to four product cards; on a phone they scroll sideways. */
export function ProductRow({ id, title, products, viewAll }: {
  id: string;
  title: string;
  products: Product[];
  viewAll?: string;
}) {
  if (!products.length) return null;
  return (
    <section aria-labelledby={id} className="pt-14">
      <div className="mb-5 flex items-baseline justify-between gap-4">
        <h2 id={id} className="text-[1.875rem] font-bold leading-[1.15] tracking-[-0.02em]">{title}</h2>
        {viewAll && <Link href={viewAll} className="whitespace-nowrap py-2.5 font-semibold text-primary hover:underline">View all</Link>}
      </div>
      <div className="related-products">
        {products.map((item) => <ProductCard key={item.id} product={item} simple />)}
      </div>
    </section>
  );
}
