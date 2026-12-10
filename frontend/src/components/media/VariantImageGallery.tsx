"use client";

import { useEffect, useState } from "react";
import { ProductGallery, type GalleryItem } from "@/components/media/ProductGallery";
import { mediaApi } from "@/services/media";

interface VariantImageGalleryProps {
  variantId: number;
  productName: string;
  fallbackItems?: GalleryItem[];
}

export function VariantImageGallery({
  variantId,
  productName,
  fallbackItems = [],
}: VariantImageGalleryProps) {
  const [items, setItems] = useState<GalleryItem[]>(fallbackItems);

  useEffect(() => {
    let mounted = true;
    mediaApi
      .resolveVariantImage(variantId, "product-detail")
      .then((res) => {
        if (!mounted || !res.url) return;
        setItems([
          {
            id: `resolved-${res.variant_id}`,
            url: res.url,
            alt: res.alt_text,
            isGenericIllustration: res.is_generic_illustration,
          },
          ...fallbackItems.filter((item) => item.url !== res.url),
        ]);
      })
      .catch(() => {
        if (mounted) setItems(fallbackItems);
      });
    return () => {
      mounted = false;
    };
  }, [variantId, fallbackItems]);

  return <ProductGallery items={items} productName={productName} />;
}
