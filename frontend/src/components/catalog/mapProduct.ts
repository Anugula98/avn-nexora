import { priceWithGst, reduction } from "@/lib/price";
import { resolvePublicBackendUrl } from "@/services/api";
import type { Product, ProductVariant } from "@/services/catalog";

/** Shown on the spool when a variant has no colour value in the catalogue. */
export const NEUTRAL_COLOUR = "#9aa3a9";
const HEX = /^#[0-9a-f]{6}$/i;

/** A picture's address, with the sizes the API has made of it. */
export interface CardPhoto {
  src: string;
  srcSet?: string;
  /** A drawing or 3D render, not a photo. */
  illustration?: boolean;
}

export interface CardVariant {
  id: number;
  sku: string;
  /** Colour name, or the variant title where the colour alone would be ambiguous. */
  name: string;
  /** Null when the catalogue has no colour value, for example "Transparent". */
  hex: string | null;
  price: number;
  gstRate: number;
  mrp: number | null;
  /** The lowest price in the 30 days before this one, or null when it never changed. */
  prior: number | null;
  discount: number;
  inStock: boolean;
  photo: CardPhoto | null;
}

export interface CardProduct {
  id: number;
  slug: string;
  title: string;
  url: string;
  text: string;
  minQuantity: number;
  /** Printed after the order: it never sells out. */
  madeToOrder: boolean;
  /** The 3D stand-in, or null for products that have none. */
  model: "spool" | "resin" | null;
  /** Spools in one pack: 1 for a single spool. */
  spools: number;
  /** The built-in models carry an AVN Nexora label, which is wrong on another brand. */
  ownBrand: boolean;
  finish: "satin" | "matte" | "gloss";
  label: string;
  photo: CardPhoto | null;
  /** Lifestyle photos, illustrations and finished prints fill the frame; product shots show the whole item. */
  fillFrame: boolean;
  /** Finished prints: their renders are marked "3D preview", because buyers expect a photo. */
  printed: boolean;
  hasColours: boolean;
  variants: CardVariant[];
}

const MODELS: Record<string, CardProduct["model"]> = { filament: "spool", resin: "resin" };

/** The catalogue has no finish field, so read it from the product name and material. */
function finishOf(words: string): CardProduct["finish"] {
  if (/\bmatte?\b|carbon|\bcf\b|wood|marble/i.test(words)) return "matte";
  return /silk|petg|translucent/i.test(words) ? "gloss" : "satin";
}

/** "AVN Nexora PLA Matte Filament" becomes "PLA Matte", which fits on the spool. */
function labelOf(product: Product): string {
  const name = product.name
    .replace(product.brand_name, "")
    .replace(/\bfilament\b/i, "")
    .replace(/\s+/g, " ")
    .trim();
  return name && name.length <= 22 ? name : product.variants[0]?.material || "Filament";
}

/** 10 for "Jet Black / 10 x 1 kg", and 1 when the variant is no pack. */
export function spoolsIn(variantTitle = ""): number {
  return Number(/(?:^|\/)\s*(\d+)\s*[x×]\s*[\d.]+\s*k?g\s*$/i.exec(variantTitle)?.[1] ?? 1);
}

export function photoOf(media?: Product["media"][number]): CardPhoto | null {
  if (!media) return null;
  const { thumb_url: small, medium_url: medium, image_url: full } = media;
  return {
    illustration: Boolean(media.is_illustration),
    src: resolvePublicBackendUrl(medium || full),
    srcSet: small && medium && small !== medium
      ? `${resolvePublicBackendUrl(small)} 300w, ${resolvePublicBackendUrl(medium)} 800w` : undefined,
  };
}

/**
 * The pictures to show for a variant: its own, then the ones of the whole product. A picture of
 * another colour is shown only for products without a 3D stand-in. A main picture that is also the
 * picture of one variant belongs to that variant.
 */
export function picturesOf(product: Product, variantId?: number): Product["media"] {
  const own = product.media.filter((item) => item.variant_id && item.variant_id === variantId);
  const ofVariants = new Set(product.media.filter((item) => item.variant_id).map((item) => item.image_url));
  const shared = product.media.filter((item) => !item.variant_id && !(own.length && ofVariants.has(item.image_url)))
    .sort((a, b) => Number(b.is_primary) - Number(a.is_primary));
  const list = [...own, ...shared];
  return list.length || MODELS[product.product_type] ? list : product.media;
}

function mapVariant(variant: ProductVariant, product: Product, repeated: Set<string>): CardVariant {
  return {
    id: variant.id,
    sku: variant.sku,
    name: variant.colour && !repeated.has(variant.colour) ? variant.colour : variant.title,
    hex: HEX.test(variant.colour_hex) ? variant.colour_hex : null,
    price: Number(variant.price_inr),
    gstRate: Number(variant.gst_rate),
    mrp: Number(variant.mrp_inr) > priceWithGst(variant.price_inr, variant.gst_rate) ? Number(variant.mrp_inr) : null,
    prior: variant.prior_price_inr ? Number(variant.prior_price_inr) : null,
    discount: reduction(variant.price_inr, variant.prior_price_inr),
    inStock: variant.stock_status === "in_stock",
    photo: photoOf(product.media.find((media) => media.variant_id === variant.id)),
  };
}

/** Maps the catalogue API product to what the product card and the 3D view need. */
export function mapProduct(product: Product): CardProduct {
  const seen = new Set<string>();
  const repeated = new Set<string>();
  for (const { colour } of product.variants) {
    if (seen.has(colour)) repeated.add(colour);
    seen.add(colour);
  }
  const main = product.media.find((media) => media.is_primary) ?? product.media[0];
  const plainPhoto = product.thumbnail_url || product.image_url;
  return {
    id: product.id,
    slug: product.slug,
    title: product.name,
    url: `/products/${product.slug}`,
    text: product.short_description,
    madeToOrder: Boolean(product.made_to_order),
    minQuantity: Math.max(1, product.min_order_quantity ?? 1),
    model: MODELS[product.product_type] ?? null,
    spools: spoolsIn(product.variants[0]?.title),
    ownBrand: /^avn nexora$/i.test(product.brand_name),
    finish: finishOf(`${product.name} ${product.variants[0]?.material ?? ""}`),
    label: labelOf(product),
    photo: photoOf(main) ?? (plainPhoto ? { src: resolvePublicBackendUrl(plainPhoto) } : null),
    fillFrame: ["printed_product", "service"].includes(product.product_type) || Boolean(main?.is_illustration)
      || /lifestyle/i.test(`${main?.image_url ?? plainPhoto} ${main?.alt_text ?? ""}`),
    printed: product.product_type === "printed_product",
    hasColours: product.variants.some((variant) => variant.colour),
    variants: product.variants.map((variant) => mapVariant(variant, product, repeated)),
  };
}
