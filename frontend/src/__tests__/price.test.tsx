import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ProductCard } from "@/components/catalog/ProductCard";
import { discountFromMrp, priceWithGst } from "@/lib/price";
import type { Product } from "@/services/catalog";

describe("prices before and with GST", () => {
  it.each([
    ["599.00", "18.00", 706.82],
    ["649.00", "18.00", 765.82],
    ["5499.00", "18.00", 6488.82],
    ["100.00", "0.00", 100],
  ])("adds GST to %s at %s%%", (price, rate, full) => {
    expect(priceWithGst(price, rate)).toBe(full);
  });

  it("measures the discount from MRP to the price with GST", () => {
    expect(discountFromMrp("599.00", "18.00", "1299.00")).toBe(46);
    expect(discountFromMrp("599.00", "18.00", "650.00")).toBe(0);
    expect(discountFromMrp("599.00", "18.00", null)).toBe(0);
  });

  it("shows both prices on a product card", () => {
    render(<ProductCard product={{
      id: 1, name: "PLA+", slug: "pla", product_type: "filament", brand_name: "AVN", category_name: "PLA",
      short_description: "", media: [],
      variants: [{
        id: 1, sku: "P1", title: "Black", price_inr: "599.00", mrp_inr: "1299.00", gst_rate: "18.00",
        hsn_code: "3916", colour: "Black", colour_hex: "", material: "PLA+", is_active: true,
        stock_status: "in_stock", low_stock_count: null,
      }],
    } as unknown as Product} />);
    expect(screen.getByText("+ GST")).toBeInTheDocument();
    expect(screen.getByText("₹706.82 incl. GST")).toBeInTheDocument();
    expect(screen.getByText("46% OFF")).toBeInTheDocument();
  });
});
