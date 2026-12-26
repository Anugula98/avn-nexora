import type { PrintOptionsResponse } from "@/services/printing";

export interface PrintChoices {
  materialId: number;
  colorId: number;
  layerHeightId: number;
  infillId: number;
  finishId: number;
  deliveryOptionId: number;
  supports: boolean;
  quantity: number;
  notes: string;
  scalePercent: number;
}

export const firstChoices: PrintChoices = {
  materialId: 0, colorId: 0, layerHeightId: 0, infillId: 0, finishId: 0, deliveryOptionId: 0,
  supports: false, quantity: 1, notes: "", scalePercent: 100,
};

/** The usual settings are the start: nobody should have to know what 0.2 mm or 20% means. */
const USUAL_LAYER_MM = 0.2;
const USUAL_INFILL = 20;

function nearest<T>(items: T[], distance: (item: T) => number): T | undefined {
  return items.length ? items.reduce((best, item) => (distance(item) < distance(best) ? item : best)) : undefined;
}

/** What can be chosen for this material, and what is chosen now. */
export function resolveChoices(options: PrintOptionsResponse | null, choices: PrintChoices) {
  const materials = options?.materials ?? [];
  const material = materials.find((item) => item.id === choices.materialId) ?? materials[0];
  const fits = (item: { material_ids: number[] }) => !!material && item.material_ids.includes(material.id);
  const colors = (options?.colors ?? []).filter(fits);
  const layers = (options?.layer_heights ?? []).filter(fits);
  const infills = (options?.infill_options ?? []).filter(fits);
  const finishes = (options?.finish_options ?? []).filter(fits);
  const deliveries = options?.delivery_options ?? [];
  const chosen = {
    material,
    color: colors.find((item) => item.id === choices.colorId) ?? colors[0],
    layer: layers.find((item) => item.id === choices.layerHeightId)
      ?? nearest(layers, (item) => Math.abs(Number(item.height_mm) - USUAL_LAYER_MM)),
    infill: infills.find((item) => item.id === choices.infillId)
      ?? nearest(infills, (item) => Math.abs(item.percentage - USUAL_INFILL)),
    finish: finishes.find((item) => item.id === choices.finishId) ?? finishes[0],
    delivery: deliveries.find((item) => item.id === choices.deliveryOptionId) ?? deliveries[0],
  };
  return { materials, colors, layers, infills, finishes, deliveries, chosen, complete: Object.values(chosen).every(Boolean) };
}

/** Share of a part that is solid even without infill: its walls, floor and roof. */
const SHELL = 0.36;

/** Rough weight of one print in grams, or null when the volume or the density is not known. */
export function estimateGrams({ volumeCm3, scalePercent, density, infillPercent }: {
  volumeCm3?: number; scalePercent: number; density?: string | null; infillPercent?: number;
}): number | null {
  const grams = Number(volumeCm3) * (scalePercent / 100) ** 3 * Number(density ?? NaN)
    * (SHELL + (1 - SHELL) * (Number(infillPercent) / 100));
  return Number.isFinite(grams) && grams > 0 ? grams : null;
}

export function aboutGrams(grams: number): string {
  if (grams >= 1000) return `About ${(grams / 1000).toFixed(1)} kg`;
  return `About ${grams < 1 ? "1" : Math.round(grams)} g`;
}

const SAVED_REQUEST = "avn.printRequest";

/** Kept in this tab while the customer signs in, so the model and the choices are still there after it. */
export function keepRequest(request: { fileId: string; choices: PrintChoices }) {
  try { sessionStorage.setItem(SAVED_REQUEST, JSON.stringify(request)); } catch { /* private mode */ }
}

export function takeRequest(): { fileId: string; choices: PrintChoices } | null {
  try {
    const saved = sessionStorage.getItem(SAVED_REQUEST);
    sessionStorage.removeItem(SAVED_REQUEST);
    const request = saved && JSON.parse(saved);
    return request && typeof request.fileId === "string" ? { fileId: request.fileId, choices: { ...firstChoices, ...request.choices } } : null;
  } catch {
    return null;
  }
}
