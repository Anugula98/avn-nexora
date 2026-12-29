"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { icons, productTypeIcons, type LucideIcon } from "@/components/ui/icons";
import { fetchStoreSearchSuggestions } from "@/services/catalog";

type Suggestion = { name: string; href: string; kind: "Category" | "Product"; icon: LucideIcon };

/** The words of the box, in this order; a kind that is not on sale is left out. */
const searchWords: [type: string, word: string][] = [
  ["printer", "printers"], ["filament", "filament"], ["printed_product", "3D prints"], ["resin", "resin"], ["scanner", "scanners"],
  ["accessory", "accessories"], ["spare_part", "spare parts"],
];

export function searchHint(productTypes: string[] = []): string {
  const words = searchWords.filter(([type]) => productTypes.includes(type)).map(([, word]) => word);
  return words.length ? `Search ${words.slice(0, 2).join(", ")}…` : "Search products…";
}

export function StoreSearch({ productTypes, onNavigate }: { productTypes?: string[]; onNavigate?: () => void }) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  /** Null until the shop has answered for the words in the box. */
  const [suggestions, setSuggestions] = useState<Suggestion[] | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLUListElement>(null);

  useEffect(() => {
    if (!open || query.trim().length < 2) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const next = await fetchStoreSearchSuggestions(query.trim(), controller.signal);
        if (!controller.signal.aborted) setSuggestions([
          ...next.categories.map((item) => ({
            name: item.name, href: `/categories/${encodeURIComponent(item.slug)}`, kind: "Category" as const, icon: icons.category,
          })),
          ...next.products.map((item) => ({
            name: item.name, href: `/products/${encodeURIComponent(item.slug)}`, kind: "Product" as const,
            icon: productTypeIcons[item.product_type] ?? icons.model,
          })),
        ]);
      } catch {
        if (!controller.signal.aborted) setSuggestions(null);
      }
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [open, query]);

  function handleKey(event: KeyboardEvent) {
    if (event.key === "Escape" && open) {
      setOpen(false);
      input.current?.focus();
    }
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    // The box first, then the suggestions, and round again.
    const stops = [input.current, ...(list.current?.querySelectorAll("a") ?? [])];
    if (stops.length < 2) return;
    event.preventDefault();
    const now = Math.max(0, stops.indexOf(document.activeElement as HTMLInputElement));
    stops[(now + (event.key === "ArrowDown" ? 1 : stops.length - 1)) % stops.length]?.focus();
  }

  return (
    <form
      action="/search"
      role="search"
      className="store-search"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      onKeyDown={handleKey}
    >
      <input
        ref={input}
        name="q"
        type="search"
        aria-label="Search products"
        placeholder={searchHint(productTypes)}
        autoComplete="off"
        maxLength={100}
        value={query}
        onFocus={() => setOpen(true)}
        onChange={(event) => {
          setQuery(event.target.value);
          setSuggestions(null);
          setOpen(true);
        }}
      />
      <button type="submit" aria-label="Submit search"><icons.search size={20} aria-hidden="true" /></button>
      {open && suggestions && (suggestions.length ? (
        <ul ref={list} aria-label="Search suggestions" className="store-search-results">
          {suggestions.map(({ icon: Icon, ...item }) => (
            <li key={item.href}>
              <Link href={item.href} onClick={() => { setOpen(false); onNavigate?.(); }}>
                <Icon size={20} aria-hidden="true" />
                <span className="min-w-0 flex-1 break-words font-medium">{item.name}</span>
                <span className="text-muted-foreground">{item.kind}</span>
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <p role="status" className="store-search-results px-4 py-3 text-sm text-muted-foreground">No suggestions for “{query.trim()}”.</p>
      ))}
    </form>
  );
}
