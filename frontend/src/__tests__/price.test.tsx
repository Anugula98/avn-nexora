import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProductCard } from "@/components/catalog/ProductCard";
import { gstSuffix, priceWithGst, reduction, sumWithGst } from "@/lib/price";
import { ProductInteractive } from "@/components/catalog/ProductInteractive";
import type { Product } from "@/services/catalog";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

describe("prices before and with GST", () => {
  it.each([
    ["599.00", "18.00", 706.82],
    ["649.00", "18.00", 765.82],
    ["5499.00", "18.00", 6488.82],
    ["100.00", "0.00", 100],
  ])("adds GST to %s at %s%%", (price, rate, full) => {
    expect(priceWithGst(price, rate)).toBe(full);
  });

  it("measures a reduction from the earlier price, never from MRP", () => {
    expect(reduction("599.00", "799.00")).toBe(25);
    expect(reduction("599.00", "599.00")).toBe(0);
    expect(reduction("599.00", null)).toBe(0);
  });

  it("adds up cart lines with GST to the paisa", () => {
    expect(sumWithGst([
      { line_total_inr: "599.00", gst_rate: "18.00" }, { line_total_inr: "649.00", gst_rate: "18.00" },
    ])).toBe(1472.64);
  });

  it("shows the full price first on a product card, and no discount from MRP", () => {
    render(<ProductCard product={{
      id: 1, name: "PLA+", slug: "pla", product_type: "filament", brand_name: "AVN", category_name: "PLA",
      short_description: "", media: [],
      variants: [{
        id: 1, sku: "P1", title: "Black", price_inr: "599.00", mrp_inr: "1299.00", gst_rate: "18.00",
        hsn_code: "3916", colour: "Black", colour_hex: "", material: "PLA+", is_active: true,
        stock_status: "in_stock", low_stock_count: null,
      }],
    } as unknown as Product} />);
    expect(screen.getByText("₹706.82").tagName).toBe("STRONG");
    expect(screen.getByText("incl. GST")).toBeInTheDocument();
    expect(screen.getByText("₹599 + 18% GST")).toBeInTheDocument();
    expect(screen.getByText("MRP ₹1,299 (incl. of all taxes)")).toBeInTheDocument();
    expect(screen.queryByText(/% off/)).not.toBeInTheDocument();
  });

  // The API sends 0 while the seller is not registered for GST (launch gate L-75).
  it("does not mention GST when none is charged", () => {
    const variant = {
      id: 1, sku: "P1", title: "Black", price_inr: "599.00", mrp_inr: "1299.00", gst_rate: "0.00",
      hsn_code: "3916", colour: "Black", colour_hex: "", material: "PLA+", is_active: true,
      stock_status: "in_stock", low_stock_count: null,
    };
    const product = {
      id: 1, name: "PLA+", slug: "pla", product_type: "filament", brand_name: "AVN", category_name: "PLA",
      short_description: "", media: [], variants: [variant],
    } as unknown as Product;
    const { container } = render(<><ProductCard product={product} /><ProductInteractive product={product} /></>);
    expect(container).not.toHaveTextContent(/GST/);
    expect(screen.getAllByText("₹599")).toHaveLength(2); // the card and the product
    expect(gstSuffix("18.00")).toBe(" incl. GST");
    expect(gstSuffix("0.00")).toBe("");
  });
});

// E-Commerce Rules 2020, rule 4(13): a reduction is shown with the lowest price of the 30 days before it.
describe("the lowest price beside a discount", () => {
  const show = (values: object) => {
    const product = {
      id: 1, name: "PLA+", slug: "pla", product_type: "filament", brand_name: "AVN", category_name: "PLA",
      short_description: "", media: [],
      variants: [{
        id: 1, sku: "P1", title: "Black", price_inr: "649.00", mrp_inr: "1299.00", gst_rate: "0.00",
        hsn_code: "3916", colour: "Black", colour_hex: "", material: "PLA+", is_active: true,
        stock_status: "in_stock", low_stock_count: null, ...values,
      }],
    } as unknown as Product;
    render(<><ProductCard product={product} /><ProductInteractive product={product} /></>);
  };

  it("names the earlier price on the card and the product page", () => {
    show({ prior_price_inr: "799.00" });
    expect(screen.getAllByText("Lowest price in the 30 days before: ₹799")).toHaveLength(2);
  });

  it.each([null, "599.00"])("says nothing without a reduction (before: %s)", (prior) => {
    show({ prior_price_inr: prior });
    expect(screen.queryByText(/Lowest price|% off|You save/)).not.toBeInTheDocument();
  });
});
