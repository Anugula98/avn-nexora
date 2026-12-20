import { describe, expect, it } from "vitest";
import {
  clampBox,
  commit,
  duplicateElement,
  fillSample,
  localProblems,
  newElement,
  redo,
  replace,
  snap,
  startHistory,
  undo,
  variableMap,
  type Layout,
} from "@/lib/labelLayout";

// The server's list (GET /labels/variables/) in the shape the Studio receives it.
const VARS = variableMap([
  { name: "mrp", label: "Maximum retail price (inclusive of all taxes)", sample: "999.00" },
  { name: "sku", label: "SKU", sample: "SAMPLE-PLA-BLK" },
]);

const empty: Layout = { schema_version: 1, elements: [] };

describe("label layout helpers", () => {
  it("snaps to the grid and leaves values alone when snapping is off", () => {
    expect(snap(3.4, 1)).toBe(3);
    expect(snap(3.76, 0.5)).toBe(4);
    expect(snap(3.123, 0)).toBe(3.12);
  });

  it("keeps boxes inside the label and at least 1 mm big", () => {
    const el = { id: "a", type: "text" as const, x: 48, y: -3, w: 20, h: 0 };
    expect(clampBox(el, 50, 30)).toMatchObject({ x: 30, y: 0, w: 20, h: 1 });
    const line = { id: "l", type: "line" as const, x: 1, y: 1, w: 10, h: 0 };
    expect(clampBox(line, 50, 30).h).toBe(0); // a horizontal line may be flat
  });

  it("gives new elements unique ids and fits them on small labels", () => {
    const a = newElement("text", [], 40, 25);
    const b = newElement("text", [a], 40, 25);
    expect(new Set([a.id, b.id]).size).toBe(2);
    const bc = newElement("barcode", [], 40, 25);
    expect(bc.x + bc.w).toBeLessThanOrEqual(40);
    expect(duplicateElement(a, [a], 40, 25).id).not.toBe(a.id);
  });

  it("fills sample data from the variable list and drops unknown names", () => {
    expect(fillSample("MRP {{mrp}} {{nope}}", VARS)).toBe("MRP 999.00 ");
  });

  it("reports elements outside the label, unknown variables and empty barcodes", () => {
    const layout: Layout = {
      schema_version: 1,
      elements: [
        { id: "t", type: "text", x: 0, y: 0, w: 10, h: 5, text: "{{evil}}" },
        { id: "b", type: "barcode", x: 45, y: 0, w: 10, h: 5, data: "" },
      ],
    };
    const text = localProblems(layout, 50, 30, VARS).join(" ");
    expect(text).toMatch(/unknown variable \{\{evil\}\}/);
    expect(text).toMatch(/b goes outside/);
    expect(text).toMatch(/b needs a value/);
  });

  it("undoes and redoes, and a new change clears redo", () => {
    const one = { ...empty, elements: [newElement("text", [], 50, 30)] };
    let h = commit(startHistory(empty), one);
    expect(h.present.elements).toHaveLength(1);
    h = undo(h);
    expect(h.present.elements).toHaveLength(0);
    h = redo(h);
    expect(h.present.elements).toHaveLength(1);
    h = undo(h);
    h = commit(h, empty);
    expect(h.future).toHaveLength(0);
    expect(undo(startHistory(empty)).present).toBe(empty); // nothing to undo is not an error
    expect(replace(h, one).past).toBe(h.past); // replace is not an undo step
  });
});
