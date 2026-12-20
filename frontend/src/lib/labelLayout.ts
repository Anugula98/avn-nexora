/**
 * Label layout model used by the Label Studio.
 *
 * This mirrors `backend/labels/schema.py`. The server stays the authority: every save and every
 * publish is validated there, so a drift here shows up as an error message, never a bad label.
 * Coordinates are millimetres from the top-left corner of the label.
 */

import type { components } from "@/services/generated/schema";

export type ElementType = "text" | "barcode" | "qr" | "line" | "rect";
export type Rotation = 0 | 90 | 180 | 270;

export interface LabelElement {
  id: string;
  type: ElementType;
  x: number;
  y: number;
  w: number;
  h: number;
  rotation?: Rotation;
  locked?: boolean;
  text?: string;
  font_size?: number;
  bold?: boolean;
  align?: "left" | "center" | "right";
  wrap?: boolean;
  data?: string;
  symbology?: "ean13" | "code128";
}

export interface Layout {
  schema_version: 1;
  elements: LabelElement[];
}

/**
 * Names a layout may use, with their label and sample value, as `GET /labels/variables/` returns
 * them. The server holds the only list (`backend/labels/schema.py`); the browser keeps no copy.
 */
export type LabelVariable = components["schemas"]["LabelVariable"];
export type VariableMap = Record<string, LabelVariable>;

export const variableMap = (list: LabelVariable[]): VariableMap =>
  Object.fromEntries(list.map((v) => [v.name, v]));

export const SIZE_PRESETS: { name: string; w: number; h: number }[] = [
  { name: "Small barcode 40 × 25", w: 40, h: 25 },
  { name: "Standard MRP 50 × 30", w: 50, h: 30 },
  { name: "Premium product 70 × 40", w: 70, h: 40 },
  { name: "Filament 100 × 50", w: 100, h: 50 },
  { name: "Electronics 100 × 75", w: 100, h: 75 },
  { name: "Shipping 100 × 150", w: 100, h: 150 },
  { name: "Warranty 50 × 25", w: 50, h: 25 },
];

const VARIABLE_PATTERN = /\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}/g;
const MAX_HISTORY = 100;

export const round2 = (n: number) => Math.round(n * 100) / 100;

/** Snap to the grid. A grid of 0 means no snapping. */
export function snap(value: number, grid: number): number {
  return round2(grid > 0 ? Math.round(value / grid) * grid : value);
}

/** Replace `{{name}}` with the sample value, as the server does with real data. */
export function fillSample(text: string, variables: VariableMap): string {
  return text.replace(VARIABLE_PATTERN, (_, name: string) => variables[name]?.sample ?? "");
}

export function variablesIn(text: string): string[] {
  return Array.from(text.matchAll(VARIABLE_PATTERN), (m) => m[1]);
}

/** Keep a box inside the label and at least 1 mm big (a line may be flat in one direction). */
export function clampBox(el: LabelElement, width: number, height: number): LabelElement {
  const flatOk = el.type === "line";
  const minW = flatOk && el.w === 0 ? 0 : 1;
  const minH = flatOk && el.h === 0 ? 0 : 1;
  const w = round2(Math.min(Math.max(el.w, minW), width));
  const h = round2(Math.min(Math.max(el.h, minH), height));
  return {
    ...el,
    w,
    h,
    x: round2(Math.min(Math.max(el.x, 0), width - w)),
    y: round2(Math.min(Math.max(el.y, 0), height - h)),
  };
}

export function nextId(elements: LabelElement[], type: ElementType): string {
  const used = new Set(elements.map((e) => e.id));
  for (let n = 1; ; n += 1) {
    const id = `${type}${n}`;
    if (!used.has(id)) return id;
  }
}

export function newElement(
  type: ElementType,
  elements: LabelElement[],
  width: number,
  height: number
): LabelElement {
  const id = nextId(elements, type);
  const base = { id, x: 2, y: 2 };
  const fit = (el: LabelElement) => clampBox(el, width, height);
  switch (type) {
    case "text":
      return fit({ ...base, type, w: Math.min(30, width - 4), h: 5, text: "{{product_name}}", font_size: 8, align: "left" });
    case "barcode":
      return fit({ ...base, type, w: Math.min(36, width - 4), h: Math.min(12, height - 4), data: "{{barcode}}", symbology: "ean13" });
    case "qr":
      return fit({ ...base, type, w: 12, h: 12, data: "{{website}}" });
    case "line":
      return fit({ ...base, type, w: Math.min(30, width - 4), h: 0 });
    default:
      return fit({ ...base, type, w: Math.min(20, width - 4), h: 10 });
  }
}

export function duplicateElement(el: LabelElement, elements: LabelElement[], width: number, height: number): LabelElement {
  return clampBox({ ...el, id: nextId(elements, el.type), x: el.x + 2, y: el.y + 2, locked: false }, width, height);
}

/** Problems the designer can see before the server does. The server's list is the real one. */
export function localProblems(layout: Layout, width: number, height: number, variables: VariableMap): string[] {
  const problems: string[] = [];
  for (const el of layout.elements) {
    if (el.x < 0 || el.y < 0 || el.x + el.w > width + 0.01 || el.y + el.h > height + 0.01) {
      problems.push(`${el.id} goes outside the ${width} × ${height} mm label.`);
    }
    for (const name of variablesIn(`${el.text ?? ""}${el.data ?? ""}`)) {
      if (!(name in variables)) problems.push(`${el.id} uses an unknown variable {{${name}}}.`);
    }
    if ((el.type === "barcode" || el.type === "qr") && !el.data) {
      problems.push(`${el.id} needs a value, for example {{barcode}}.`);
    }
  }
  return problems;
}

// ---- undo / redo -------------------------------------------------------------------------

export interface History {
  past: Layout[];
  present: Layout;
  future: Layout[];
}

export const startHistory = (present: Layout): History => ({ past: [], present, future: [] });

/** Record `next` as a new step. */
export function commit(h: History, next: Layout): History {
  return { past: [...h.past, h.present].slice(-MAX_HISTORY), present: next, future: [] };
}

/** Change the current layout without making an undo step (used while dragging). */
export const replace = (h: History, next: Layout): History => ({ ...h, present: next });

export function undo(h: History): History {
  if (h.past.length === 0) return h;
  return { past: h.past.slice(0, -1), present: h.past[h.past.length - 1], future: [h.present, ...h.future] };
}

export function redo(h: History): History {
  if (h.future.length === 0) return h;
  return { past: [...h.past, h.present], present: h.future[0], future: h.future.slice(1) };
}
