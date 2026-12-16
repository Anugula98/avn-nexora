"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useRef, useState } from "react";
import { Modal } from "@/components/ui/dialog";
import { Loading, Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { fetchProductBySlug, type Product } from "@/services/catalog";

const loading = () => (
  <Loading label="Loading product preview…" className="grid gap-6 md:grid-cols-2">
    <Skeleton className="aspect-square rounded-xl" />
    <div className="space-y-4"><Skeleton className="h-8 w-4/5" /><Skeleton className="h-24" /><Skeleton className="h-11 w-1/2" /></div>
  </Loading>
);
const ProductInteractive = dynamic(
  () => import("./ProductInteractive").then((module) => module.ProductInteractive), { loading },
);

export function QuickProduct({ slug, name }: { slug: string; name: string }) {
  const panel = useRef<HTMLDialogElement>(null);
  const [product, setProduct] = useState<Product | null>();

  async function load() {
    setProduct(undefined);
    setProduct(await fetchProductBySlug(slug).catch(() => null));
  }
  function openPreview() {
    panel.current?.showModal();
    if (!product) void load();
  }

  return (
    <>
      <button type="button" onClick={openPreview}>
        Quick view<span className="sr-only"> of {name}</span>
      </button>
      <Modal
        ref={panel} label={`Preview of ${name}`} closeLabel="Close product preview"
        title={
          <Link
            href={`/products/${encodeURIComponent(slug)}`} onClick={() => panel.current?.close()}
            className="py-3 text-sm font-semibold text-primary underline"
          >
            View full details
          </Link>
        }
      >
        {product ? <ProductInteractive product={product} preview />
          : product === null ? <ErrorState title="The product preview could not be loaded" onRetry={() => void load()} />
            : loading()}
      </Modal>
    </>
  );
}
