"use client";

import Link from "next/link";
import { SignInLink } from "@/components/account/SignInLink";
import { useMemo, useState } from "react";
import { FallbackImage } from "@/components/media/FallbackImage";
import { Button, buttonVariants } from "@/components/ui/button";
import { icons } from "@/components/ui/icons";
import { Price } from "@/components/ui/price";
import { Swatches } from "@/components/ui/swatches";
import { toast } from "@/components/ui/toast";
import { useCanRun3D } from "@/hooks/useCanRun3D";
import { useHydrated } from "@/hooks/useHydrated";
import { useWishlist } from "@/hooks/useWishlist";
import { ApiError } from "@/services/api";
import { addToCart, type Product } from "@/services/catalog";
import { mapProduct } from "./mapProduct";
import { MaterialView } from "./MaterialView";
import { QuickProduct } from "./QuickProduct";

/**
 * The one product card: homepage, shop, search and related products. A product without a photo
 * shows its 3D illustration. Styles: "Product cards" in globals.css.
 */
export function ProductCard({ product, compact = false, list = false, simple = false }: {
  product: Product;
  /** Shows 4 colours instead of 9, for narrow columns. */
  compact?: boolean;
  /** Picture left, details in the middle, price and buttons right. */
  list?: boolean;
  /** Related products: only the price, "View details" and the heart. */
  simple?: boolean;
}) {
  const card = useMemo(() => mapProduct(product), [product]);
  const { variants } = card;
  const limit = compact ? 4 : 9;
  const [selectedId, setSelectedId] = useState((variants.find((variant) => variant.inStock) ?? variants[0])?.id);
  const [allColours, setAllColours] = useState(false);
  const [wants3D, setWants3D] = useState(false);
  const [busy, setBusy] = useState(false);
  const [cartError, setCartError] = useState<string | null>(null);
  const wishlist = useWishlist();
  const hydrated = useHydrated();

  const selected = variants.find((variant) => variant.id === selectedId) ?? variants[0];
  // Without colours the card cannot say which variant it would add, so the choice is made on the product page.
  const mustChoose = !card.hasColours && variants.length > 1;
  // A personalised product needs the customer's text, which only the product page asks for.
  const needsText = Boolean(product.personal_text_label);
  const cheapest = mustChoose ? variants.reduce((low, variant) => variant.price < low.price ? variant : low) : selected;
  const manyPrices = mustChoose && variants.some((variant) => variant.price !== cheapest.price);
  const inStock = mustChoose ? variants.some((variant) => variant.inStock) : Boolean(selected?.inStock);

  const photo = selected?.photo ?? card.photo;
  const can3D = useCanRun3D(Boolean(photo && card.model));
  const show3D = card.model !== null && (!photo || (wants3D && can3D));

  let shown = allColours ? variants : variants.slice(0, limit);
  if (selected && !shown.includes(selected)) shown = [...shown.slice(0, -1), selected];
  const isSaved = Boolean(selected) && wishlist.saved.includes(selected.id);

  function select(id: string | number) {
    setSelectedId(Number(id));
    setCartError(null);
    wishlist.clearError();
  }

  async function add() {
    setBusy(true);
    setCartError(null);
    try {
      await addToCart(selected.id, card.minQuantity);
      toast({ text: `Added ${selected.name} (${selected.sku}) to cart.`, link: { label: "View cart", href: "/cart" } });
    } catch (error) {
      setCartError(error instanceof ApiError ? error.message : "Could not add to cart.");
    } finally {
      setBusy(false);
    }
  }

  const noPicture = <icons.noImage size={24} aria-hidden="true" />;
  const heart = (className: string) => selected && (
    <button
      type="button" className={className} aria-pressed={isSaved} disabled={!hydrated}
      aria-label={`Save ${card.title} to wishlist`} onClick={() => void wishlist.toggle(selected.id)}
    >
      <icons.wishlist size={20} fill={isSaved ? "currentColor" : "none"} aria-hidden="true" />
    </button>
  );
  const wishlistError = wishlist.error && (
    <p role="alert" className="mt-2 text-sm text-danger">
      {wishlist.error.text} {wishlist.error.signIn && <SignInLink className="font-semibold underline">Sign in</SignInLink>}
    </p>
  );
  return (
    <article className="product-card" data-simple={simple || undefined} data-sku={selected?.sku} data-list={list || undefined} data-turn>
      <div className="product-card-view">
        {show3D ? <MaterialView card={card} variant={selected} /> : photo ? (
          <FallbackImage
            src={photo.src} srcSet={photo.srcSet} sizes="(max-width: 620px) 50vw, (max-width: 1280px) 33vw, 420px"
            alt={card.title} fallback={noPicture} loading="lazy" decoding="async"
            className={card.fillFrame ? "object-cover" : "object-contain p-3"}
          />
        ) : noPicture}
        {!show3D && card.printed && photo?.illustration && <span className="preview-tag">3D preview</span>}
        {!simple && heart("product-card-save")}
        {!simple && photo && card.model && can3D && (
          <button type="button" className="product-card-3d" aria-pressed={show3D} onClick={() => setWants3D(!wants3D)}>
            <icons.view3d size={16} aria-hidden="true" />3D view<span className="sr-only"> of {card.title}</span>
          </button>
        )}
      </div>

      <div className="product-card-body">
        <h3><Link href={card.url}>{card.title}</Link></h3>
        {card.text && <p className="product-card-text">{card.text}</p>}
        {!simple && card.hasColours && selected && (
          <>
            <p className="product-card-colour">Colour: <b>{selected.name}</b></p>
            <Swatches
              label={`Colour of ${card.title}`} selected={selected.id} onSelect={select}
              items={shown.map(({ id, name, hex, inStock: available }) => ({ key: id, name, hex, soldOut: !available }))}
              more={variants.length - shown.length} onMore={() => setAllColours(true)}
            />
          </>
        )}
      </div>

      {simple ? (
        <div className="product-card-side">
          {cheapest
            ? <Price amount={cheapest.price} gstRate={cheapest.gstRate} mrp={cheapest.mrp} prior={cheapest.prior} from={manyPrices} />
            : <p className="text-sm text-muted-foreground">Price unavailable</p>}
          {!inStock && <p className="product-card-stock">Out of stock</p>}
          <div className="product-card-actions">
            <Link className={buttonVariants({ variant: "accent", className: "flex-1 text-base" })} href={card.url}>
              View details<span className="sr-only"> of {card.title}</span>
            </Link>
            {heart("grid size-[2.875rem] shrink-0 place-items-center rounded-md border border-border text-violet hover:bg-muted")}
          </div>
          {wishlistError}
        </div>
      ) : <div className="product-card-side">
        <div className="product-card-buy">
          {cheapest ? (
            <div>
              <Price
                amount={cheapest.price} gstRate={cheapest.gstRate} mrp={cheapest.mrp} prior={cheapest.prior}
                from={manyPrices}
              />
              <p className="product-card-stock" data-in-stock={inStock} aria-live="polite">
                {!inStock ? "Out of stock" : card.madeToOrder ? "Printed to order" : "In stock"}
              </p>
            </div>
          ) : <p className="text-sm text-muted-foreground">Price unavailable</p>}
          {inStock && !mustChoose && !needsText ? (
            <Button variant="cart" loading={busy} disabled={!hydrated} onClick={() => void add()}>
              {busy ? "Adding…" : "Add to cart"}
              <span className="sr-only"> {card.title}{card.hasColours && `, ${selected.name}`}</span>
            </Button>
          ) : (
            <Link className={buttonVariants({ variant: "accent" })} href={card.url}>
              {!inStock ? "View details" : needsText ? "Personalise" : "View options"}<span className="sr-only"> of {card.title}</span>
            </Link>
          )}
        </div>
        {cartError && <p role="alert" className="mt-2 text-sm text-danger">{cartError}</p>}
        {wishlistError}
        <div className="product-card-links">
          <QuickProduct slug={card.slug} name={card.title} />
          <Link href={`/compare?ids=${card.id}`}>Compare<span className="sr-only"> {card.title}</span></Link>
        </div>
      </div>}
    </article>
  );
}
