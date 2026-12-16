"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { gstSuffix } from "@/lib/price";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/services/api";
import {
  compareProductsApi,
  fetchProducts,
  type CompareResult,
  type Product,
} from "@/services/catalog";

export default function ComparePage() {
  const [products, setProducts] = useState<Product[]>([]);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [comparison, setComparison] = useState<CompareResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const ids = new URLSearchParams(window.location.search).get("ids");
    const initialIds = [...new Set((ids || "").split(",").map(Number))]
      .filter((id) => Number.isSafeInteger(id) && id > 0).slice(0, 4);
    fetchProducts().then((res) => {
      setProducts(res.results);
      setSelectedIds(initialIds);
    }, () => setError("The product list could not be loaded."));
  }, []);

  function toggleProduct(id: number) {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 4 ? [...prev, id] : prev
    );
  }

  async function handleCompare() {
    setError(null);
    setComparison(null);
    try {
      const res = await compareProductsApi(selectedIds);
      setComparison(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Comparison failed.");
    }
  }

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Compare Products (2–4 of same type)</h1>
      <div className="flex flex-wrap gap-2">
        {products.map((p) => (
          <button
            key={p.id}
            type="button"
            aria-pressed={selectedIds.includes(p.id)}
            onClick={() => toggleProduct(p.id)}
            className={`rounded-md border px-3 py-1.5 text-xs font-semibold ${
              selectedIds.includes(p.id)
                ? "border-primary bg-primary/10 text-foreground"
                : "border-border bg-surface text-muted-foreground"
            }`}
          >
            {p.name} ({p.product_type})
          </button>
        ))}
      </div>
      <Button type="button" onClick={handleCompare} disabled={selectedIds.length < 2}>
        Compare Selected ({selectedIds.length})
      </Button>

      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      {comparison && (
        <div className="overflow-x-auto rounded-lg border border-border">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border bg-muted">
                <th className="p-3 font-semibold">Attribute</th>
                {comparison.products.map((p) => (
                  <th key={p.id} className="p-3 font-bold">
                    <Link href={`/products/${p.slug}`} className="text-primary hover:underline">
                      {p.name}
                    </Link>
                    <p className="text-xs font-normal text-muted-foreground">₹{p.min_price_inr}{gstSuffix(p.gst_rate)}</p>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {comparison.attribute_rows.map((row) => (
                <tr key={row.code} className="border-b border-border last:border-b-0">
                  <td className="p-3 font-medium">
                    {row.group_name && (
                      <span className="block text-[11px] uppercase tracking-wide text-muted-foreground">
                        {row.group_name}
                      </span>
                    )}
                    <span>{row.name} {row.unit ? `(${row.unit})` : ""}</span>
                  </td>
                  {row.values.map((val, idx) => (
                    <td key={idx} className="p-3 text-muted-foreground">
                      {val}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
