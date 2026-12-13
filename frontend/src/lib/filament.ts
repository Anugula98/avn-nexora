import type { Product, ProductVariant } from "@/services/catalog";

export interface Finish {
  name: "matte" | "silk" | "metallic" | "satin";
  roughness: number;
  metalness: number;
}

const finishes: [RegExp, Finish][] = [
  [/\b(metal|metallic|steel|bronze|copper)\b/i, { name: "metallic", roughness: 0.32, metalness: 0.85 }],
  [/\bsilk(y)?\b/i, { name: "silk", roughness: 0.2, metalness: 0.3 }],
  [/\b(matte?|matt)\b/i, { name: "matte", roughness: 0.95, metalness: 0 }],
];
const satin: Finish = { name: "satin", roughness: 0.5, metalness: 0.02 };

/** The catalogue has no finish field, so read it from the words staff already use for a variant. */
export function variantFinish(
  variant: Pick<ProductVariant, "title" | "material" | "colour">
): Finish {
  const words = `${variant.title} ${variant.material} ${variant.colour}`;
  return finishes.find(([pattern]) => pattern.test(words))?.[1] ?? satin;
}

const HEX = /^#[0-9a-f]{6}$/i;

/** Which 3D view a product page can offer, if any. A real model wins over the generic shape. */
export function product3DView(
  product: Product,
  variant?: ProductVariant
): { kind: "model"; url: string } | { kind: "material"; shape: "spool" | "bottle"; colour: string; finish: Finish } | null {
  if (product.model_3d_url) return { kind: "model", url: product.model_3d_url };
  if (!["filament", "resin"].includes(product.product_type)) return null;
  if (!variant || !HEX.test(variant.colour_hex)) return null;
  return {
    kind: "material",
    shape: product.product_type === "resin" ? "bottle" : "spool",
    colour: variant.colour_hex,
    finish: variantFinish(variant),
  };
}
