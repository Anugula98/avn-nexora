"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ProductPicture } from "@/components/account/ProductPicture";
import { mapProduct, NEUTRAL_COLOUR } from "@/components/catalog/mapProduct";
import { Button, buttonVariants } from "@/components/ui/button";
import { formatPrice, priceWithGst } from "@/lib/price";
import { besideType } from "@/lib/suggestions";
import { cn } from "@/lib/utils";
import { ApiError } from "@/services/api";
import { addToCart, fetchProductCompatibilityBundle, fetchProducts, type CartItem, type CartSummary } from "@/services/catalog";
import { cartToast } from "./cartToast";

interface Suggestion {
  slug: string;
  name: string;
  type: string;
  image: string;
  /** A filament without a picture shows a spool in this colour. */
  colour: string;
  /** With GST. */
  price: number;
  many: boolean;
  /** Only for a product without anything to choose. */
  variantId: number | null;
}

const SHOWN = 2;

/** Two products to go with the added one: what staff linked to it, or else a mix of what can be bought. */
async function find(added: CartItem, inCart: Set<string>): Promise<{ title: string; items: Suggestion[] }> {
  const linked = await fetchProductCompatibilityBundle(added.product_slug).then((bundle) => bundle?.verified_compatible ?? [], () => []);
  const goesWell = linked.filter((item) => item.default_variant_id !== null && !inCart.has(item.slug)).slice(0, SHOWN);
  if (goesWell.length) {
    return {
      title: "Goes well with this",
      items: goesWell.map((item) => ({
        slug: item.slug, name: item.name, type: item.product_type, image: item.image_url, colour: item.colour_hex || NEUTRAL_COLOUR,
        price: priceWithGst(item.min_price_inr, item.gst_rate), many: false, variantId: item.default_variant_id,
      })),
    };
  }
  const type = added.product_type ?? "";
  const lists = await Promise.all([...besideType(type), type].map((product_type) => (
    fetchProducts({ product_type, in_stock: "true" }).then((page) => page.results, () => [])
  )));
  const canBuy = lists.map((list) => list.filter((item) => !inCart.has(item.slug) && item.variants.some((variant) => variant.stock_status === "in_stock")));
  // One of each kind first, then the next of each kind.
  const mixed = Array.from({ length: SHOWN }, (_, place) => canBuy.flatMap((list) => list[place] ?? [])).flat();
  return {
    title: "You may also like",
    items: mixed.slice(0, SHOWN).map((item) => {
      const card = mapProduct(item);
      const prices = card.variants.map((variant) => priceWithGst(variant.price, variant.gstRate));
      return {
        slug: item.slug, name: item.name, type: item.product_type, image: card.photo?.src ?? "",
        colour: (card.variants.find((variant) => variant.inStock) ?? card.variants[0]).hex ?? NEUTRAL_COLOUR,
        price: Math.min(...prices), many: new Set(prices).size > 1,
        variantId: item.variants.length === 1 && !item.personal_text_label ? item.variants[0].id : null,
      };
    }),
  };
}

/** In the popup after adding a product. Nothing shows until, or unless, there is something to suggest. */
export function CartSuggestions({ cart, added }: { cart: CartSummary; added: CartItem }) {
  const [found, setFound] = useState<Awaited<ReturnType<typeof find>> | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    find(added, new Set(cart.items.map((item) => item.product_slug))).then((result) => { if (active) setFound(result); }, () => undefined);
    return () => { active = false; };
  }, [added, cart]);

  async function add(item: Suggestion) {
    if (item.variantId === null) return;
    setBusy(item.slug);
    setError("");
    try {
      cartToast(await addToCart(item.variantId, 1), item.variantId, [item.name]);
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "Could not add to cart.");
    } finally {
      setBusy("");
    }
  }

  if (!found?.items.length) return null;
  return (
    <div className="mb-2 mr-2 mt-3 border-t border-border pt-3">
      <p className="font-semibold">{found.title}</p>
      {error && <p role="alert" className="mt-1 text-danger">{error}</p>}
      <ul className="mt-2 space-y-2">
        {found.items.map((item, index) => (
          // On a phone one is enough: the popup must not cover the page.
          <li key={item.slug} className={cn("items-center gap-3", index ? "hidden sm:flex" : "flex")}>
            <ProductPicture small src={item.image} type={item.type} colour={item.colour} />
            <div className="min-w-0 flex-1">
              <Link href={`/products/${encodeURIComponent(item.slug)}`} className="line-clamp-2 font-semibold hover:text-primary hover:underline">{item.name}</Link>
              <p className="text-muted-foreground">{item.many && "From "}{formatPrice(item.price)}</p>
            </div>
            {item.variantId === null ? (
              <Link href={`/products/${encodeURIComponent(item.slug)}`} className={buttonVariants({ variant: "outline", size: "sm" })}>View<span className="sr-only"> {item.name}</span></Link>
            ) : (
              <Button variant="outline" size="sm" loading={busy === item.slug} disabled={!!busy} onClick={() => void add(item)}>Add<span className="sr-only"> {item.name} to cart</span></Button>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
