import type { Product } from "@/services/catalog";

/** The kinds of product that are used together with another kind. */
export const goesWith: Record<string, string[]> = {
  printer: ["filament", "accessory", "spare_part"],
  filament: ["accessory", "printer", "spare_part"],
  resin: ["accessory", "printer", "spare_part"],
  accessory: ["filament", "printer", "spare_part"],
  spare_part: ["printer", "accessory", "filament"],
  scanner: ["printer", "accessory"],
};

const ROW = 4;

/**
 * Two rows of four without repeats. `related`: products of the same type, nearest first. `more`: in
 * turn one of each other kind, filled up with the rest of the same type; only what can be bought.
 */
export function pickSuggestions(product: Product, sameType: Product[], otherKinds: Product[][]): { related: Product[]; more: Product[] } {
  const same = new Map(sameType.map((item) => [item.id, item]));
  same.delete(product.id);
  const near = [...same.values()];
  const canBuy = (item: Product) => item.variants.some((variant) => variant.stock_status === "in_stock");
  const kinds = otherKinds.map((items) => items.filter(canBuy));
  const inTurn = Array.from({ length: ROW }, (_, place) => kinds.flatMap((items) => items[place] ?? [])).flat();
  return { related: near.slice(0, ROW), more: [...inTurn, ...near.slice(ROW).filter(canBuy)].slice(0, ROW) };
}
