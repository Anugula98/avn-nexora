import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({ push: vi.fn(), fetchProducts: vi.fn(), facets: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: mocks.push }) }));
vi.mock("@/components/catalog/ProductCard", () => ({ ProductCard: ({ product }: { product: { name: string } }) => <p>{product.name}</p> }));
vi.mock("@/services/catalog", () => ({
  fetchProducts: mocks.fetchProducts,
  fetchProductFacets: mocks.facets,
  fetchBrands: async () => [{ slug: "avn-nexora", name: "AVN Nexora" }, { slug: "other", name: "Other" }],
  fetchCategories: async () => [{ slug: "pla-filaments", name: "PLA Filaments" }],
}));

import { CatalogListing, type CatalogParams } from "@/components/catalog/CatalogListing";

const show = async (params: CatalogParams = {}, route = "/shop") => render(await CatalogListing({ route, params }));
const address = (name: string) => screen.getByRole("link", { name }).getAttribute("href");

beforeEach(() => {
  vi.clearAllMocks();
  vi.stubGlobal("matchMedia", () => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
  mocks.fetchProducts.mockResolvedValue({
    count: 30, next: "more", previous: null, results: Array.from({ length: 12 }, (_, id) => ({ id, name: `Product ${id}`, variants: [] })),
  });
  mocks.facets.mockResolvedValue({
    material: ["PLA", "PETG"], colour: [], product_types: [{ value: "filament", label: "Filament" }],
    attribute_filters: [
      { code: "diameter", name: "Diameter", unit: "mm", data_type: "decimal", min: 1.75, max: 2.85, options: [] },
      { code: "finish", name: "Finish", unit: "", data_type: "text", options: ["Silk"] },
    ],
  });
});

describe("shop list", () => {
  it("names the filters that are on, and removes one or all of them", async () => {
    await show({ category: "pla-filaments", min_price: "1500", min_diameter: "1.75", finish: "Silk", sort: "name", utm: "x", page: "2" });
    const active = within(screen.getByRole("list", { name: "Active filters" }));
    expect(active.getAllByRole("listitem").map((item) => item.textContent?.trim())).toEqual([
      "PLA Filaments", "From ₹1,500", "Diameter (mm) from 1.75", "Finish: Silk", "Clear all",
    ]);
    expect(address("PLA Filaments, remove filter")).toBe("/shop?min_price=1500&min_diameter=1.75&finish=Silk&sort=name&utm=x");
    expect(address("Clear all")).toBe("/shop?sort=name&utm=x");
  });

  it("applies a new order at once and keeps the filters", async () => {
    await show({ material: "PLA", page: "3" });
    fireEvent.change(screen.getByLabelText("Sort by"), { target: { value: "price_asc" } });
    expect(mocks.push).toHaveBeenCalledWith("/shop?material=PLA&sort=price_asc");
  });

  it("leaves empty fields out of the address, and hides a filter without a choice", async () => {
    await show({ sort: "name" }, "/search");
    expect(screen.queryByLabelText("Colour")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Product type")).not.toBeInTheDocument(); // only one type is on sale
    fireEvent.change(screen.getByLabelText("Keyword or SKU"), { target: { value: " PLA+ " } });
    fireEvent.change(screen.getByLabelText("Brand"), { target: { value: "avn-nexora" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply filters" }));
    expect(mocks.push).toHaveBeenCalledWith("/search?sort=name&q=PLA%2B&brand=avn-nexora");
  });

  it("numbers the pages from the size of the first one", async () => {
    await show({ material: "PLA" });
    expect(screen.getByText("30 products")).toBeInTheDocument();
    expect(address("Page 3")).toBe("/shop?material=PLA&page=3");
    expect(screen.getByRole("link", { name: "Page 1" })).toHaveAttribute("aria-current", "page");
  });

  it("says that no printers are sold when somebody looks for one", async () => {
    const { unmount } = await show({ q: "Printer" });
    expect(address("Send us your model")).toBe("/custom-print");
    unmount();
    mocks.facets.mockResolvedValue({ product_types: [{ value: "filament", label: "Filament" }, { value: "printer", label: "Printer" }] });
    const second = await show({ q: "printer" });
    expect(screen.queryByText(/We do not sell/)).not.toBeInTheDocument();
    second.unmount();
  });

  it("tells an empty result from a shop that cannot be reached", async () => {
    mocks.fetchProducts.mockResolvedValueOnce({ count: 0, next: null, previous: null, results: [] });
    const { unmount } = await show({ q: "zzz" });
    expect(screen.getByRole("heading", { name: "No matching products" })).toBeInTheDocument();
    expect(address("Clear all filters")).toBe("/shop");
    unmount();
    mocks.fetchProducts.mockRejectedValueOnce(new Error("503"));
    await show();
    expect(screen.getByRole("alert")).toHaveTextContent("not available");
  });
});
