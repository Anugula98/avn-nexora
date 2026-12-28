import type { ProductVariant } from "@/services/catalog";

const SEPARATOR = " / ";
const MEASURE = /^\d+(\.\d+)?\s*(mm|cm|inch(es)?|in)\b/i;

export interface ChoiceRow {
  label: string;
  /** In the order of the variants, so the cheapest comes first. */
  values: string[];
}

const partsOf = (variant: ProductVariant) => variant.title.split(SEPARATOR).map((part) => part.trim());

/**
 * One row of buttons for each part of titles such as "15 cm / Hand painted", or null when the
 * titles are not all built that way.
 */
export function choiceRows(variants: ProductVariant[]): ChoiceRow[] | null {
  const parts = variants.map(partsOf);
  const count = parts[0]?.length ?? 0;
  if (count < 2 || parts.some((item) => item.length !== count) || new Set(variants.map((item) => item.title)).size !== variants.length) return null;
  const rows = parts[0].map((_, column) => {
    const values = [...new Set(parts.map((item) => item[column]))];
    return { label: values.every((value) => MEASURE.test(value)) ? "Size" : "Finish", values };
  });
  // Two rows with one name would confuse a screen reader.
  return new Set(rows.map((row) => row.label)).size === rows.length ? rows : null;
}

/** True for "15 cm / Hand painted", where the first part is a size and not a colour. */
export const startsWithSize = (variant: ProductVariant) => MEASURE.test(variant.title) && variant.title.includes(SEPARATOR);

export const partOf = (variant: ProductVariant, column: number) => partsOf(variant)[column];

/** The variant with this value that keeps most of what is chosen now. */
export function withPart(variants: ProductVariant[], selected: ProductVariant, column: number, value: string): ProductVariant | undefined {
  const now = partsOf(selected);
  const same = (variant: ProductVariant) => partsOf(variant).filter((part, index) => index !== column && part === now[index]).length;
  return variants.filter((variant) => partOf(variant, column) === value).sort((a, b) => same(b) - same(a))[0];
}
