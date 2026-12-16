"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { icons } from "@/components/ui/icons";
import { useRef, useState } from "react";
import { fetchProductBySlug, type Product } from "@/services/catalog";

const ProductInteractive = dynamic(
  () => import("./ProductInteractive").then((module) => module.ProductInteractive),
  { loading: () => <p role="status">Loading product preview…</p> },
);

export function QuickProduct({ slug, name }: { slug: string; name: string }) {
  const panel = useRef<HTMLDialogElement>(null);
  const [product, setProduct] = useState<Product | null>();

  async function openPreview() {
    panel.current?.showModal();
    if (!product) {
      setProduct(undefined);
      setProduct(await fetchProductBySlug(slug).catch(() => null));
    }
  }

  return (
    <>
      <button type="button" className="text-sm font-semibold text-primary hover:underline" onClick={() => void openPreview()}>
        Quick view<span className="sr-only"> of {name}</span>
      </button>
      <dialog className="store-dialog" ref={panel} aria-label={`Preview of ${name}`}>
        <div className="mb-4 flex items-center justify-between">
          <Link href={`/products/${encodeURIComponent(slug)}`} className="text-sm font-semibold text-primary underline" onClick={() => panel.current?.close()}>View full details</Link>
          <form method="dialog"><button className="store-icon" aria-label="Close product preview"><icons.close size={20} aria-hidden="true" /></button></form>
        </div>
        {product ? <ProductInteractive product={product} preview /> : (
          product === null ? <p role="alert">The product preview could not be loaded.</p> :
            <p role="status">Loading product preview…</p>
        )}
      </dialog>
    </>
  );
}
