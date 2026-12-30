"use client";

import { useRouter } from "next/navigation";
import {
  createContext, useContext, useMemo, useRef, useState, useSyncExternalStore, type ReactNode, type RefObject,
} from "react";
import { addedText, cartToast } from "@/components/ui/cartToast";
import { useHydrated } from "@/hooks/useHydrated";
import { useLiveStock } from "@/hooks/useLiveStock";
import { useWishlist } from "@/hooks/useWishlist";
import { ApiError } from "@/services/api";
import { addToCart, type Product, type ProductVariant } from "@/services/catalog";
import { mapProduct, picturesOf, type CardProduct, type CardVariant } from "./mapProduct";

interface Choice {
  product: Product;
  /** The smaller version in the quick view. */
  preview: boolean;
  card: CardProduct;
  variants: ProductVariant[];
  selected: ProductVariant | undefined;
  /** The chosen variant as the pictures and the 3D view need it. */
  look: CardVariant | undefined;
  /** The colour, or the title where the colour does not tell the variants apart. */
  name: string;
  pictures: Product["media"];
  inStock: boolean;
  select: (id: number) => void;
  minimum: number;
  quantity: number;
  setQuantity: (quantity: number) => void;
  /** The customer's own text for a personalised product. */
  personalText: string;
  setPersonalText: (text: string) => void;
  /** How often the customer tried to buy without the text; 0 once there is one. */
  textMissing: number;
  busy: "cart" | "buy" | null;
  cannotBuy: boolean;
  add: (from: "panel" | "bar" | "buy") => Promise<void>;
  added: string | null;
  error: string | null;
  messages: RefObject<HTMLDivElement | null>;
  wishlist: ReturnType<typeof useWishlist>;
  hydrated: boolean;
}

const ChoiceContext = createContext<Choice | null>(null);

function useSkuInAddress(): string | null {
  return useSyncExternalStore(
    (changed) => {
      window.addEventListener("popstate", changed);
      return () => window.removeEventListener("popstate", changed);
    },
    () => new URLSearchParams(window.location.search).get("sku"),
    () => null, // the page is built once for every visitor, so the server does not know it
  );
}

/** The chosen variant, its live price and stock, and buying it. Every part of the page shares it. */
export function ProductChoice({ product, preview = false, children }: {
  product: Product;
  preview?: boolean;
  children: ReactNode;
}) {
  const router = useRouter();
  // False in the server HTML, true once hydrated: a click before hydration would be silently lost.
  const hydrated = useHydrated();
  const messages = useRef<HTMLDivElement>(null);
  const sku = useSkuInAddress();
  const [pickedId, setPickedId] = useState<number | null>(null);
  const minimum = Math.max(1, product.min_order_quantity ?? 1);
  const [quantity, setQuantity] = useState(minimum);
  const [personalText, setText] = useState("");
  const [textMissing, setTextMissing] = useState(0);
  const [added, setAdded] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<"cart" | "buy" | null>(null);
  const wishlist = useWishlist();

  const variants = useLiveStock(preview ? null : product.slug, product.variants);
  const first = (
    (!preview && sku && product.variants.find((variant) => variant.sku === sku))
    || product.variants.find((variant) => variant.stock_status === "in_stock")
  ) || product.variants[0];
  const selected = variants.find((variant) => variant.id === (pickedId ?? first?.id)) ?? variants[0];
  const inStock = selected?.stock_status === "in_stock";
  const card = useMemo(() => mapProduct(product), [product]);
  const look = card.variants.find((variant) => variant.id === selected?.id);
  const pictures = useMemo(() => picturesOf(product, selected?.id), [product, selected?.id]);

  function select(id: number) {
    setPickedId(id);
    setAdded(null);
    setError(null);
    wishlist.clearError();
    const variant = product.variants.find((item) => item.id === id);
    if (preview || !variant) return;
    // A link to this colour, without a new step in the browser's history.
    const address = new URL(window.location.href);
    address.searchParams.set("sku", variant.sku);
    window.history.replaceState(null, "", address);
  }

  async function add(from: "panel" | "bar" | "buy") {
    if (!selected || busy) return;
    if (product.personal_text_label && !personalText.trim()) {
      setAdded(null);
      setTextMissing((times) => times + 1);
      return;
    }
    setBusy(from === "buy" ? "buy" : "cart");
    setError(null);
    setAdded(null);
    const own = product.personal_text_label ? `“${personalText.trim()}”` : "";
    const name = [product.name, look?.name, own];
    try {
      const cart = await addToCart(selected.id, quantity, product.personal_text_label ? personalText.trim() : undefined, from !== "buy");
      if (from === "buy") router?.push("/checkout");
      else {
        // Beside the button the message is on the page too: the popup must not be read out twice.
        // The quick view covers the popup, so there the message is all.
        if (from === "panel") setAdded(addedText(name));
        if (!preview) cartToast(cart, selected.id, name, from === "panel");
      }
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : "Could not add to cart.");
      // The button at the bottom of the screen can be far from the message.
      if (from === "bar") setTimeout(() => messages.current?.scrollIntoView({ block: "center" }));
    } finally {
      setBusy(null);
    }
  }

  function setPersonalText(text: string) {
    setText(text);
    setTextMissing(0);
    setAdded(null);
  }

  return (
    <ChoiceContext.Provider value={{
      product, preview, card, variants, selected, look, name: look?.name ?? "", pictures, inStock, select, minimum, quantity, setQuantity,
      personalText, setPersonalText, textMissing, busy, cannotBuy: !hydrated || !inStock, add, added, error, messages, wishlist, hydrated,
    }}>
      {children}
    </ChoiceContext.Provider>
  );
}

export function useOptionalChoice(): Choice | null {
  return useContext(ChoiceContext);
}

export function useProductChoice(): Choice {
  const choice = useContext(ChoiceContext);
  if (!choice) throw new Error("useProductChoice needs a ProductChoice above it.");
  return choice;
}
