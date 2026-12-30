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

/** The other kinds of product to suggest after one went into the cart. */
export const besideType = (type: string) => (type === "printed_product" ? ["filament"] : ["printed_product", ...(goesWith[type] ?? []).slice(0, 1)]);

const ROW = 4;

/**
 * Twelve products without repeats, what can be bought first. `related`: four of the same type,
 * nearest first. `more`: up to four of the other kinds in turn, only what can be bought, then the
 * rest of the same type, up to eight in all.
 */
export function pickSuggestions(product: Product, sameType: Product[], otherKinds: Product[][]): { related: Product[]; more: Product[] } {
  const same = new Map(sameType.map((item) => [item.id, item]));
  same.delete(product.id);
  const canBuy = (item: Product) => item.variants.some((variant) => variant.stock_status === "in_stock");
  const near = [...same.values()].sort((a, b) => Number(canBuy(b)) - Number(canBuy(a)));
  const kinds = otherKinds.map((items) => items.filter(canBuy));
  const inTurn = Array.from({ length: ROW }, (_, place) => kinds.flatMap((items) => items[place] ?? [])).flat();
  return { related: near.slice(0, ROW), more: [...inTurn.slice(0, ROW), ...near.slice(ROW)].slice(0, 2 * ROW) };
}
