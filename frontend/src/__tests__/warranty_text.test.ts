import { describe, expect, it } from "vitest";
import { warrantyText } from "@/lib/warranty";

// Owner, 2026-12-16: filament has no warranty, so its products hold 0 months.
describe("warranty on the product page", () => {
  it("does not promise a cover of 0 months", () => {
    expect(warrantyText(0)).toBe("No warranty period");
  });
  it("shows the months", () => {
    expect(warrantyText(1)).toBe("1 month");
    expect(warrantyText(12)).toBe("12 months");
  });
});
