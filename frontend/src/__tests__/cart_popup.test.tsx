import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MiniCart } from "@/components/layout/MiniCart";
import { cartToast } from "@/components/ui/cartToast";
import { Toaster } from "@/components/ui/toast";
import type { CartItem, CartSummary } from "@/services/catalog";
import { mockApi } from "@/test/mockApi";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }), usePathname: () => "/" }));
afterEach(() => vi.unstubAllGlobals());

const line = (over: Partial<CartItem> = {}): CartItem => ({
  line_id: 1, variant_id: 7, sku: "S-1", title: "Jet Black", product_name: "DEMO Stand", product_slug: "demo-stand", quantity: 2,
  unit_price_inr: "300.00", gst_rate: "0.00", line_total_inr: "600.00", stock_status: "in_stock", product_type: "printed_product", ...over,
});
const cart = (items: CartItem[], over: Partial<CartSummary> = {}): CartSummary => ({
  cart_id: 1, items, subtotal_inr: "600.00", warnings: [], ...over,
});

describe("the small cart", () => {
  const open = async () => {
    render(<MiniCart count={2} />);
    fireEvent.click(screen.getByRole("button", { name: "Cart, 2 items" }));
    return within(await screen.findByRole("dialog", { name: "Your cart" }));
  };

  it("changes the number, and takes a product out", async () => {
    const calls = mockApi([
      { path: "/cart/", body: cart([line()]) },
      { method: "POST", path: "/cart/items/", body: cart([line({ quantity: 3, line_total_inr: "900.00" })], { subtotal_inr: "900.00" }) },
      { method: "DELETE", path: "/cart/items/7/", body: cart([], { subtotal_inr: "0.00" }) },
    ]);
    const box = await open();
    fireEvent.click(await box.findByRole("button", { name: "Increase quantity" }));
    await waitFor(() => expect(box.getAllByText("₹900")).toHaveLength(2));
    expect(calls.find((call) => call.method === "POST")?.body).toEqual({ variant_id: 7, line_id: 1, quantity: 3 });
    fireEvent.click(box.getByRole("button", { name: /^Remove/ }));
    expect(await box.findByText("Your cart is empty.")).toBeInTheDocument();
  });

  it("goes back to the old number when the server refuses the new one", async () => {
    mockApi([{ path: "/cart/", body: cart([line()]) }, { method: "POST", path: "/cart/items/", status: 400, body: { detail: "Only 2 left." } }]);
    const box = await open();
    fireEvent.click(await box.findByRole("button", { name: "Increase quantity" }));
    expect(await box.findByText("Only 2 left.")).toBeInTheDocument();
    expect(box.getByRole("textbox", { name: /^Quantity for DEMO Stand/ })).toHaveValue("2");
  });

  it.each([
    [null, null], ["500.00", "Your order has free delivery."], ["999.00", "Add ₹399 more for free delivery."],
  ])("with free delivery from %s says %s", async (from, text) => {
    mockApi([{ path: "/cart/", body: cart([line()], { free_delivery_from_inr: from }) }]);
    const box = await open();
    await box.findByText("DEMO Stand");
    if (text) expect(box.getByText(text)).toBeInTheDocument();
    else expect(box.queryByText(/free delivery/)).not.toBeInTheDocument();
  });
});

describe("the popup after adding", () => {
  const show = (summary: CartSummary) => {
    render(<Toaster />);
    act(() => cartToast(summary, 7, ["DEMO Stand"]));
  };
  const compatible = (items: object[]) => ({ path: "/catalog/products/demo-stand/compatible/", body: { product_slug: "demo-stand", verified_compatible: items } });
  const linked = {
    id: 9, name: "DEMO Filament", slug: "demo-filament", product_type: "filament", brand_name: "", image_url: "",
    min_price_inr: "800.00", gst_rate: "0.00", default_variant_id: 90, colour_hex: "#112233",
  };

  it("suggests what staff linked to the product, and adds it", async () => {
    const calls = mockApi([compatible([linked]), { method: "POST", path: "/cart/items/", body: cart([line(), line({ line_id: 2, variant_id: 90, quantity: 1 })], { subtotal_inr: "1400.00" }) }]);
    show(cart([line()]));
    expect(await screen.findByText("Goes well with this")).toBeInTheDocument();
    expect(document.querySelector<HTMLElement>(".spool-picture")?.style.getPropertyValue("--filament")).toBe("#112233");
    expect(screen.getByText("2 of this in your cart. Cart total: ₹600")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^Add/ }));
    expect(await screen.findByText("Added DEMO Filament successfully to the cart.")).toBeInTheDocument();
    expect(calls.find((call) => call.method === "POST")?.body).toEqual({ variant_id: 90, quantity: 1, add: true });
  });

  it("else suggests other products that can be bought, one of each kind", async () => {
    const product = (id: number, name: string, product_type: string, variants: number) => ({
      id, name, slug: `p-${id}`, product_type, brand_name: "", short_description: "", media: [],
      variants: Array.from({ length: variants }, (_, i) => ({ id: id * 10 + i, sku: `${id}-${i}`, title: `T${i}`, colour: "", colour_hex: "", price_inr: `${100 + i}.00`, mrp_inr: "0", gst_rate: "0", stock_status: "in_stock" })),
    });
    mockApi([compatible([])]);
    const others = vi.mocked(fetch).getMockImplementation()!;
    vi.mocked(fetch).mockImplementation(async (url, init) => {
      const type = new URL(String(url), "http://localhost").searchParams.get("product_type");
      if (!type) return others(url, init);
      return Response.json({ results: type === "filament" ? [product(3, "DEMO PLA", "filament", 2)] : [product(4, "DEMO Vase", type, 1), product(5, "DEMO Third", type, 1)] });
    });
    show(cart([line()]));
    expect(await screen.findByText("You may also like")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /^View\s*DEMO PLA$/ })).toHaveAttribute("href", "/products/p-3"); // has a choice
    expect(screen.getByText("From ₹100")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Add\s*DEMO Vase to cart$/ })).toBeInTheDocument();
    expect(screen.queryByText("DEMO Third")).not.toBeInTheDocument();
  });

  it("does not suggest what is already in the cart", async () => {
    const calls = mockApi([compatible([linked])]);
    show(cart([line(), line({ line_id: 2, variant_id: 90, product_slug: "demo-filament" })]));
    await waitFor(() => expect(calls.length).toBeGreaterThan(1)); // looked for others too
    expect(screen.queryByText("DEMO Filament")).not.toBeInTheDocument();
    expect(screen.getByText("Added DEMO Stand successfully to the cart.")).toBeInTheDocument();
  });
});
