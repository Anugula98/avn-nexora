"use client";

import { Package, Rotate3d } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { QuickProduct } from "@/components/catalog/QuickProduct";
import { FallbackImage } from "@/components/media/FallbackImage";
import { useCanRun3D } from "@/hooks/useCanRun3D";
import { useHydrated } from "@/hooks/useHydrated";
import { formatInr } from "@/lib/price";
import { ApiError } from "@/services/api";
import { addToCart, type Product } from "@/services/catalog";
import { mapProduct, NEUTRAL_COLOUR } from "./mapProduct";
import { Swatches } from "./Swatches";
import { Turntable } from "./Turntable";

const SHOWN = 9;
const whole = (amount: number) => formatInr(amount).replace(/\.00$/, "");

/** Flat spool in the selected colour, for devices without 3D and while the 3D view loads. */
function FlatSpool({ colour }: { colour: string }) {
  return (
    <svg className="h3d-flat-spool" viewBox="0 0 100 100" aria-hidden="true">
      <circle cx="50" cy="50" r="48" fill="#22272b" />
      <circle cx="50" cy="50" r="33" fill="none" stroke={colour} strokeWidth="20" />
      <circle cx="50" cy="50" r="18" fill="#e9edef" />
      <circle cx="50" cy="50" r="9" fill="#22272b" />
    </svg>
  );
}

export function ProductCard3D({ product }: { product: Product }) {
  const card = useMemo(() => mapProduct(product), [product]);
  const { variants } = card;
  const first = Math.max(0, variants.findIndex((variant) => variant.inStock));
  const [selectedId, setSelectedId] = useState(variants[first]?.id);
  // All colours are shown at once when the first one in stock would be behind the "+N" button.
  const [all, setAll] = useState(first >= SHOWN);
  const [wants3D, setWants3D] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ text: string; failed?: boolean } | null>(null);
  const hydrated = useHydrated();

  const selected = variants.find((variant) => variant.id === selectedId) ?? variants[0];
  const photo = selected?.photo ?? card.photo;
  const can3D = useCanRun3D(Boolean(photo && card.model));
  const show3D = card.model !== null && (!photo || (wants3D && can3D));
  const shown = all ? variants : variants.slice(0, SHOWN);

  function select(id: string | number) {
    setSelectedId(Number(id));
    setMessage(null);
  }

  async function add() {
    if (!selected) return;
    setBusy(true);
    setMessage(null);
    try {
      await addToCart(selected.id, card.minQuantity);
      setMessage({ text: `Added ${selected.name} (${selected.sku}) to cart.` });
    } catch (error) {
      setMessage({ text: error instanceof ApiError ? error.message : "Could not add to cart.", failed: true });
    } finally {
      setBusy(false);
    }
  }

  const noPicture = <Package size={42} aria-hidden="true" />;
  return (
    <article className="h3d-product" data-sku={selected?.sku}>
      <div className="h3d-product-view" data-turn>
        {show3D && card.model ? (
          <Turntable
            model={card.model} plain={!card.ownBrand}
            options={{ finish: card.finish, label: card.label }}
            colour={card.model === "spool" ? selected?.hex ?? NEUTRAL_COLOUR : undefined}
            angle={card.model === "spool" ? -0.62 : 0} elevation={0.12} zoom={1.12}
            label={`3D illustration of ${card.title}${selected && card.hasColours ? ` in ${selected.name}` : ""}`}
            fallback={card.model === "spool" ? <FlatSpool colour={selected?.hex ?? NEUTRAL_COLOUR} /> : noPicture}
          />
        ) : photo ? (
          <FallbackImage src={photo} alt={card.title} fallback={noPicture} loading="lazy" decoding="async" />
        ) : noPicture}
        {!!selected?.discount && <span className="h3d-off">{selected.discount}% off</span>}
        {photo && card.model && can3D && (
          <button type="button" className="h3d-view-toggle" aria-pressed={show3D} onClick={() => setWants3D(!wants3D)}>
            <Rotate3d size={16} aria-hidden="true" />3D view<span className="sr-only"> of {card.title}</span>
          </button>
        )}
      </div>
      <h3><Link href={card.url}>{card.title}</Link></h3>
      {card.text && <p className="h3d-product-text">{card.text}</p>}
      {card.hasColours && selected && (
        <>
          <p className="h3d-colour-name">Colour: <b>{selected.name}</b></p>
          <Swatches
            label={`Colour of ${card.title}`} selected={selected.id} onSelect={select}
            items={shown.map(({ id, name, hex, inStock }) => ({ key: id, name, hex, soldOut: !inStock }))}
            more={variants.length - shown.length} onMore={() => setAll(true)}
          />
        </>
      )}
      <div className="h3d-buy">
        {selected ? (
          <div>
            <p className="h3d-price">
              <strong>{whole(selected.price)}</strong> {selected.hasGst && <span>+ GST</span>}
              {selected.mrp !== null && <span>MRP <s>{whole(selected.mrp)}</s></span>}
            </p>
            {selected.hasGst && <p className="h3d-price-note">{formatInr(selected.priceWithGst)} incl. GST</p>}
            <p className="h3d-stock" data-in-stock={selected.inStock} aria-live="polite">
              {selected.inStock ? "In stock" : "Out of stock"}
            </p>
          </div>
        ) : <p className="h3d-price-note">Price unavailable</p>}
        {selected?.inStock ? (
          <button type="button" className="h3d-button h3d-primary" disabled={!hydrated || busy} onClick={() => void add()}>
            {busy ? "Adding…" : "Add to cart"}
            <span className="sr-only">: {card.title}{card.hasColours && `, ${selected.name}`}</span>
          </button>
        ) : (
          <Link className="h3d-button" href={card.url}>View details<span className="sr-only"> of {card.title}</span></Link>
        )}
      </div>
      {message && (
        <p className="h3d-message" role={message.failed ? "alert" : "status"} data-failed={message.failed}>
          {message.text} {!message.failed && <Link href="/cart">View cart</Link>}
        </p>
      )}
      <div className="h3d-product-links">
        <QuickProduct slug={card.slug} name={card.title} />
        <Link href={`/compare?ids=${card.id}`}>Compare<span className="sr-only"> {card.title}</span></Link>
      </div>
    </article>
  );
}
