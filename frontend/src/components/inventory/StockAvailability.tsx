"use client";

import { useEffect, useState } from "react";
import { inventoryApi, type PublicStockAvailability } from "@/services/inventory";

interface StockAvailabilityProps {
  variantId: number;
  initialInStock?: boolean;
}

export function StockAvailability({ variantId, initialInStock }: StockAvailabilityProps) {
  const [data, setData] = useState<PublicStockAvailability | null>(
    initialInStock !== undefined
      ? {
          variant_id: variantId,
          in_stock: initialInStock,
          status: initialInStock ? "in_stock" : "out_of_stock",
        }
      : null
  );
  const [loading, setLoading] = useState(initialInStock === undefined);

  useEffect(() => {
    let mounted = true;
    inventoryApi
      .getPublicAvailability(variantId)
      .then((res) => {
        if (mounted) setData(res);
      })
      .catch(() => {
        if (mounted) {
          setData((prev) => prev ?? { variant_id: variantId, in_stock: false, status: "out_of_stock" });
        }
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [variantId]);

  if (loading) {
    return <span className="text-xs text-slate-500">Checking availability...</span>;
  }

  const inStock = data?.in_stock ?? false;
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
        inStock ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"
      }`}
    >
      {inStock ? "In Stock" : "Out of Stock"}
    </span>
  );
}
