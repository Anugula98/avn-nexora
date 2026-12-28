import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProductCard } from "@/components/catalog/ProductCard";
import { discountFromMrp, gstSuffix, priceWithGst } from "@/lib/price";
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
    expect(screen.getByText("46% off")).toBeInTheDocument();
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
    expect(gstSuffix("18.00")).toBe(" + GST");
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

  it("names the price itself when it never changed", () => {
    show({ prior_price_inr: null });
    expect(screen.getAllByText("Lowest price in the last 30 days: ₹649")).toHaveLength(2);
  });

  it("says nothing without a discount", () => {
    show({ mrp_inr: null, prior_price_inr: "799.00" });
    expect(screen.queryByText(/Lowest price/)).not.toBeInTheDocument();
  });
});
