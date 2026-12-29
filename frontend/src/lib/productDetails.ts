import { startsWithSize } from "@/lib/variantChoices";
import { warrantyText } from "@/lib/warranty";
import type { Product, ProductAttribute, ProductVariant } from "@/services/catalog";

export interface Row { code: string; name: string; value: string }
export interface SpecTable { code: string; name: string; rows: Row[] }
export interface PrintSetting {
  code: string;
  name: string;
  value: string;
  /** What stood in brackets behind the value, such as "heated bed optional". */
  note: string;
  /** The filled part of the bar in percent, and the words at its ends. */
  bar: { start: number; length: number; from: string; to: string } | null;
}

const SETTINGS = "print-settings";
const RANGE = /^\s*(\d+(?:\.\d+)?)\s*(?:[-–]\s*(\d+(?:\.\d+)?))?\s*$/;
/** Filament and resin have three tables. Other products keep the groups of the catalogue. */
const MATERIAL_GROUPS = ["material-properties", "technical-specifications", "physical-dimensions"];
const PRINTING_GROUPS = ["printing-performance", "temperature-specifications", SETTINGS];

function withUnit(value: string, unit: string): string {
  return unit ? `${value}${unit === "%" ? "" : " "}${unit}` : value;
}

function shown({ value, unit, data_type }: ProductAttribute): string {
  if (data_type === "boolean") return /^(true|1|yes)$/i.test(value) ? "Yes" : "No";
  return withUnit(data_type === "range" ? value.replace(/\s*-\s*/, "–") : value, unit);
}

function groupsOf(product: Product) {
  return product.grouped_specifications?.length
    ? product.grouped_specifications
    : product.attributes?.length ? [{ code: "all", name: "Specifications", position: 0, attributes: product.attributes }] : [];
}

/** "1 kg" of "Red / 1 kg", "15 cm, Unpainted" of "15 cm / Unpainted". Empty when the title is only a colour. */
export function packOf(variant: ProductVariant): string {
  const parts = variant.title.split(" / ");
  if (startsWithSize(variant)) return parts.join(", ");
  return parts.length > 1 ? parts[parts.length - 1].trim() : "";
}

/** "1 kg spool, 1.75 mm": what one piece is, from the variant's title and the diameter. */
export function packLine(product: Product, variant: ProductVariant): string {
  const pack = packOf(variant);
  const spool = product.product_type === "filament" && /^(\d+ ?x ?)?[\d.]+ ?k?g$/i.test(pack);
  const diameter = groupsOf(product).flatMap((group) => group.attributes).find((item) => item.code === "diameter");
  return [
    pack && (spool ? `${pack} ${/x/i.test(pack) ? "spools" : "spool"}` : pack),
    product.product_type === "filament" && diameter ? shown(diameter) : "",
  ].filter(Boolean).join(", ");
}

/** Filament settings by code, in this order, and the ends of their bars when the attribute has none of its own. */
const FILAMENT_SETTINGS: Record<string, { unit: string; min: number; max: number }> = {
  nozzle_temperature: { unit: "°C", min: 180, max: 300 },
  bed_temperature: { unit: "°C", min: 0, max: 120 },
  max_print_speed: { unit: "mm/s", min: 0, max: 300 },
  cooling_fan: { unit: "%", min: 0, max: 100 },
};
/** "210–240 °C", "Up to 50 mm/s", "100%", each with or without "(a note)" behind it. */
const WRITTEN = /^\s*(up to\s+)?(\d+(?:\.\d+)?)\s*(?:[-–]\s*(\d+(?:\.\d+)?))?\s*(°C|mm\/s|%)\s*(?:\((.+)\))?\s*$/i;

/** Nozzle, bed, speed and fan, each with its place on the scale. */
export function printSettings(product: Product): PrintSetting[] {
  const known = ["filament", "resin"].includes(product.product_type) ? Object.keys(FILAMENT_SETTINGS) : [];
  const place = ({ code }: ProductAttribute) => known.includes(code) ? known.indexOf(code) : known.length;
  return groupsOf(product)
    .flatMap((group) => group.attributes.filter((item) => group.code === SETTINGS || known.includes(item.code)))
    .sort((a, b) => place(a) - place(b))
    .map((item) => printSetting(item, known.includes(item.code) ? FILAMENT_SETTINGS[item.code] : undefined));
}

function printSetting(item: ProductAttribute, usual?: { unit: string; min: number; max: number }): PrintSetting {
  const { code, name } = item;
  // The unit is in the value itself when the attribute is plain text.
  const written = usual && !item.unit ? WRITTEN.exec(item.value) : null;
  const text = written?.[4] === usual?.unit ? written : null;
  const found = text ? [text[0], text[1] ? "0" : text[2], text[1] ? text[2] : text[3]] : RANGE.exec(item.value);
  const note = text?.[5] ?? "";
  if (!found) return { code, name, value: shown(item), note, bar: null };
  const unit = text ? text[4] : item.unit;
  const min = item.scale_min ?? usual?.min;
  const max = item.scale_max ?? usual?.max;
  const low = Number(found[1]);
  const high = Number(found[2] ?? found[1]);
  const isFan = unit === "%";
  const value = low === high ? withUnit(String(high), unit)
    : low === 0 && (!isFan || text?.[1]) ? `Up to ${withUnit(String(high), unit)}`
    : withUnit(`${low}–${high}`, unit);
  if (min == null || max == null || max <= min) return { code, name, value, note, bar: null };
  const at = (number: number) => Math.max(0, Math.min(100, ((number - min) / (max - min)) * 100));
  const start = low === high ? 0 : at(low); // one value fills the bar up to it
  return {
    code, name, value, note,
    bar: {
      start, length: Math.max(2, at(high) - start),
      from: isFan && min === 0 ? "Off" : min === 0 && unit === "mm/s" ? "0" : withUnit(String(min), unit),
      to: isFan && max === 100 ? "Full" : withUnit(String(max), unit),
    },
  };
}

/** Every specification that the API gives for the chosen variant, in tables. */
export function specTables(product: Product, variant: ProductVariant | undefined): SpecTable[] {
  const own = new Map((variant?.resolved_attributes ?? [])
    .filter((item) => item.source === "variant" || item.is_variant_attribute).map((item) => [item.code, item]));
  const row = (item: ProductAttribute): Row => {
    const value = shown(own.get(item.code) ?? item);
    own.delete(item.code);
    return { code: item.code, name: item.name, value };
  };
  const inBars = new Set(printSettings(product).map((item) => item.code));
  const groups = groupsOf(product).map(({ code, name, attributes }) => {
    return { code, name, rows: attributes.filter((item) => !inBars.has(item.code)).map(row) };
  });
  for (const code of inBars) own.delete(code);
  const all = groups.flatMap((group) => group.rows);

  // "1.75 mm ± 0.03 mm" on one line.
  const diameter = all.find((item) => item.code === "diameter");
  const tolerance = all.find((item) => item.code === "diameter_tolerance");
  const joined = diameter && tolerance;
  if (joined) diameter.value += ` ${/^[±+]/.test(tolerance.value) ? "" : "± "}${tolerance.value}`;
  const kept = groups.map((group) => ({ ...group, rows: group.rows.filter((item) => !(joined && item === tolerance)) }));

  const details: Row[] = [];
  const add = (code: string, name: string, value?: string | null | false) => {
    if (value && !all.some((item) => item.code === code)) details.push({ code, name, value });
  };
  if (variant) {
    if (startsWithSize(variant)) add("size_choice", "Size and finish", packOf(variant));
    else add("pack_size", "Pack size", packOf(variant));
    add("colour", "Colour", variant.colour);
    add("sku", "SKU", variant.sku);
    add("hsn", "HSN", variant.hsn_code);
    add("gst", "GST", Number(variant.gst_rate) > 0 && `${Number(variant.gst_rate)}%`);
  }
  add("brand", "Brand", product.brand_name);
  for (const item of own.values()) add(item.code, item.name, shown(item));
  const end: Row[] = [];
  const weight = variant?.weight_grams || product.weight_grams;
  const size = variant?.dimensions_cm || product.dimensions_cm;
  if (weight) end.push({ code: "weight", name: "Shipping weight", value: `${weight.toLocaleString("en-IN")} g` });
  if (size) end.push({ code: "size", name: "Package size (cm)", value: size });
  const origin = [
    ["country_of_origin", "Country of origin", product.country_of_origin],
    ["manufacturer", "Manufacturer", product.manufacturer],
    ["packer_importer", "Packed or imported by", product.packer_importer],
  ];
  for (const [code, name, value] of origin) {
    if (code && name && value && !all.some((item) => item.code === code)) end.push({ code, name, value });
  }
  if (product.warranty_months !== undefined) end.push({ code: "warranty", name: "Warranty", value: warrantyText(product.warranty_months) });

  let tables: SpecTable[];
  if (["filament", "resin"].includes(product.product_type)) {
    const pick = (codes: string[]) => kept.filter((group) => codes.includes(group.code)).flatMap((group) => group.rows);
    const isWeight = (item: Row) => item.code === "spool_weight";
    const material = pick(MATERIAL_GROUPS);
    const rest = kept.filter((group) => ![...MATERIAL_GROUPS, ...PRINTING_GROUPS].includes(group.code)).flatMap((group) => group.rows);
    const type = variant?.material && !all.some((item) => item.code === "material")
      ? [{ code: "material", name: "Material", value: variant.material }] : [];
    tables = [
      { code: "material", name: "Material", rows: [...type, ...material.filter((item) => !isWeight(item))] },
      { code: "printing", name: "Printing", rows: pick(PRINTING_GROUPS) },
      { code: "details", name: "Product details", rows: [...details, ...material.filter(isWeight), ...rest, ...end] },
    ];
  } else {
    tables = [
      ...kept.map(({ code, name, rows }) => ({ code, name: name || "Specifications", rows })),
      { code: "details", name: "Product details", rows: [...details, ...end] },
    ];
  }
  return tables.filter((table) => table.rows.length);
}

const entities: Record<string, string> = {
  amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " ", deg: "°", plusmn: "±", times: "×", micro: "µ", middot: "·", bull: "•",
  ndash: "–", mdash: "—", hellip: "…", lsquo: "‘", rsquo: "’", ldquo: "“", rdquo: "”", frac12: "½", sup2: "²", sup3: "³", le: "≤", ge: "≥",
  reg: "®", trade: "™",
};

function decode(whole: string, name: string): string {
  if (!name.startsWith("#")) return entities[name.toLowerCase()] ?? whole;
  const code = /^#x/i.test(name) ? parseInt(name.slice(2), 16) : Number(name.slice(1));
  return code >= 32 && code <= 0x10ffff ? String.fromCodePoint(code) : whole;
}

/** "Key features" as separate lines of plain text: staff type them as HTML or as one line each. */
export function featureLines(text: string | undefined): string[] {
  const lines = (text ?? "")
    .replace(/<(script|style)\b[\s\S]*?<\/\1\s*>/gi, "")
    // Inside an HTML list item a line break is only a space.
    .replace(/<li\b[\s\S]*?<\/li>/gi, (item) => `${item.replace(/\s+/g, " ")}\n`)
    .replace(/<\/?(br|p|div|ul|ol|li|h[1-6])\b[^>]*>/gi, "\n")
    .replace(/<\/?[a-z][^>]*>/gi, "")
    .replace(/&(#x[\da-f]+|#\d+|[a-z]+\d*);/gi, decode)
    .split("\n")
    .map((line) => line.replace(/^\s*[-•*–✓✔]\s+/, "").replace(/\s+/g, " ").trim());
  return [...new Set(lines.filter(Boolean))];
}

/** The short list beside the price holds this many highlights; the others join the key features. */
const TOP_HIGHLIGHTS = 5;

export function featuresOf(product: Product): { highlights: string[]; features: string[] } {
  const highlights = [...new Set((product.highlights ?? []).map((line) => line.trim()).filter(Boolean))];
  const top = highlights.slice(0, TOP_HIGHLIGHTS);
  const rest = [...featureLines(product.key_features), ...highlights.slice(TOP_HIGHLIGHTS)];
  return { highlights: top, features: [...new Set(rest)].filter((line) => !top.includes(line)) };
}

export interface QuickFact { code: string; name: string; value: string; section: "print-settings" | "specifications" }

const QUICK_FACTS: [string, string, QuickFact["section"]][] = [
  ["nozzle_temperature", "Nozzle", "print-settings"], ["bed_temperature", "Bed", "print-settings"],
  ["max_print_speed", "Max speed", "print-settings"], ["heat_resistance", "Heat up to", "specifications"],
];

/** Up to four numbers under the picture of a filament. Each opens the section it comes from. */
export function quickFacts(product: Product): QuickFact[] {
  if (product.product_type !== "filament") return [];
  const settings = printSettings(product);
  const all = groupsOf(product).flatMap((group) => group.attributes);
  return QUICK_FACTS.flatMap(([code, name, section]) => {
    const setting = settings.find((item) => item.code === code);
    const other = all.find((item) => item.code === code);
    const value = setting ? setting.bar && setting.value.replace(/^up to /i, "") : other && shown(other);
    return value && value.length <= 16 ? [{ code, name, value, section }] : [];
  });
}

export interface CommonQuestion { question: string; answer: string }

const COMMON: [string, string][] = [
  ["bambu_ams", "Does it work with Bambu Lab AMS?"], ["nozzle_type", "Which nozzle do I need?"],
  ["dry_before_use", "Do I need to dry it before use?"], ["bed_temperature", "What bed temperature should I use?"],
  ["enclosure", "Do I need an enclosure?"],
];

/** Questions that many buyers of filament ask, answered with the product's own specifications. */
export function commonQuestions(product: Product): CommonQuestion[] {
  if (product.product_type !== "filament") return [];
  const all = groupsOf(product).flatMap((group) => group.attributes);
  return COMMON.flatMap(([code, question]) => {
    const found = all.find((item) => item.code === code);
    const text = found ? shown(found).trim() : "";
    return text ? [{ question, answer: `${text[0].toUpperCase()}${text.slice(1)}${/[.!?]$/.test(text) ? "" : "."}` }] : [];
  }).slice(0, 4);
}

/** What a buyer can write about when nobody has reviewed the product yet. */
export function reviewIdeas(product: Product): string[] {
  return product.product_type === "filament"
    ? ["How smooth did your print come out?", "Does the colour match the picture?", "Which printer and settings did you use?", "Did the spool arrive safely packed?"]
    : ["Does it look like the pictures?", "How is the quality?", "Did it arrive safely packed?"];
}
