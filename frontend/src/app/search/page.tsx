"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ProductCard } from "@/components/catalog/ProductCard";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { fetchProducts, fetchSuggestions, type Product } from "@/services/catalog";

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [productType, setProductType] = useState("");
  const [material, setMaterial] = useState("");
  const [colour, setColour] = useState("");
  const [inStockOnly, setInStockOnly] = useState(false);
  const [suggestions, setSuggestions] = useState<{ name: string; slug: string }[]>([]);
  const [results, setResults] = useState<Product[]>([]);
  const [loading, setLoading] = useState(false);

  async function runSearch(e?: React.FormEvent) {
    if (e) e.preventDefault();
    setLoading(true);
    try {
      const data = await fetchProducts({
        q: query || undefined,
        product_type: productType || undefined,
        material: material || undefined,
        colour: colour || undefined,
        in_stock: inStockOnly ? "true" : undefined,
      });
      setResults(data.results);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    runSearch();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const timer = setTimeout(async () => {
      if (query.trim().length >= 2) {
        const list = await fetchSuggestions(query);
        setSuggestions(list);
      } else {
        setSuggestions([]);
      }
    }, 200);
    return () => clearTimeout(timer);
  }, [query]);

  return (
    <div className="space-y-6 py-4">
      <h1 className="text-3xl font-bold">Search Catalog</h1>
      <form onSubmit={runSearch} className="grid gap-4 rounded-lg border border-border bg-surface p-4 md:grid-cols-5">
        <div className="md:col-span-2 relative">
          <Label htmlFor="search-q">Keyword or SKU</Label>
          <Input
            id="search-q"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g. PLA+, Nexora, 0.4mm"
          />
          {suggestions.length > 0 && (
            <ul className="absolute z-20 mt-1 w-full rounded-md border border-border bg-surface shadow-lg">
              {suggestions.map((s) => (
                <li key={s.slug}>
                  <Link
                    href={`/products/${s.slug}`}
                    className="block px-3 py-2 text-sm hover:bg-muted text-foreground"
                  >
                    {s.name}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <Label htmlFor="filter-type">Type</Label>
          <select
            id="filter-type"
            value={productType}
            onChange={(e) => setProductType(e.target.value)}
            className="h-10 w-full rounded-md border border-border bg-surface px-3 text-sm text-foreground"
          >
            <option value="">All Types</option>
            <option value="printer">3D Printer</option>
            <option value="scanner">3D Scanner</option>
            <option value="filament">Filament</option>
            <option value="resin">Resin</option>
            <option value="accessory">Accessory</option>
            <option value="spare_part">Spare Part</option>
          </select>
        </div>
        <div>
          <Label htmlFor="filter-material">Material / Colour</Label>
          <div className="flex gap-2">
            <Input
              id="filter-material"
              value={material}
              onChange={(e) => setMaterial(e.target.value)}
              placeholder="PLA+"
            />
            <Input
              aria-label="Colour"
              value={colour}
              onChange={(e) => setColour(e.target.value)}
              placeholder="Cyan"
            />
          </div>
        </div>
        <div className="flex flex-col justify-end gap-2">
          <label className="inline-flex items-center gap-2 text-xs text-foreground">
            <input
              type="checkbox"
              checked={inStockOnly}
              onChange={(e) => setInStockOnly(e.target.checked)}
            />
            In Stock Only
          </label>
          <Button type="submit" disabled={loading}>
            {loading ? "Searching..." : "Search"}
          </Button>
        </div>
      </form>

      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {results.map((p) => (
          <ProductCard key={p.id} product={p} />
        ))}
      </div>
    </div>
  );
}
