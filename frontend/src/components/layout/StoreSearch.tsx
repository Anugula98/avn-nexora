"use client";

import Link from "next/link";
import { icons } from "@/components/ui/icons";
import { useEffect, useRef, useState } from "react";
import { fetchStoreSearchSuggestions } from "@/services/catalog";

type Suggestion = { name: string; href: string; kind: "Category" | "Product" };

export function StoreSearch() {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open || query.trim().length < 2) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const next = await fetchStoreSearchSuggestions(query.trim(), controller.signal);
        if (!controller.signal.aborted) setSuggestions([
          ...next.categories.map((item) => ({ name: item.name, href: `/categories/${encodeURIComponent(item.slug)}`, kind: "Category" as const })),
          ...next.products.map((item) => ({ name: item.name, href: `/products/${encodeURIComponent(item.slug)}`, kind: "Product" as const })),
        ]);
      } catch {
        if (!controller.signal.aborted) setSuggestions([]);
      }
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [open, query]);

  return (
    <form
      action="/search"
      role="search"
      className="store-search"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) {
          setOpen(false);
          input.current?.focus();
        }
      }}
    >
      <input
        ref={input}
        name="q"
        type="search"
        aria-label="Search products"
        placeholder="Search printers, filament, parts…"
        autoComplete="off"
        maxLength={100}
        value={query}
        onFocus={() => setOpen(true)}
        onChange={(event) => {
          setQuery(event.target.value);
          setSuggestions([]);
          setOpen(true);
        }}
      />
      <button type="submit" aria-label="Submit search"><icons.search size={20} aria-hidden="true" /></button>
      {open && suggestions.length > 0 && (
        <ul aria-label="Search suggestions" className="store-search-results">
          {suggestions.map((item) => (
            <li key={item.href}>
                  <Link href={item.href} onClick={() => setOpen(false)}>
                    <span>{item.name}</span><span className="text-xs text-muted-foreground">{item.kind}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </form>
  );
}
