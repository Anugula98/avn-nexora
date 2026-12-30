import React from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  can3D: true,
  scene: { setTheme: vi.fn(), setColor: vi.fn(), setLayer: vi.fn(), setPlaying: vi.fn(), destroy: vi.fn(), total: 110 },
  view: { turn: vi.fn(), setColor: vi.fn(), replace: vi.fn(), destroy: vi.fn(), yaw: 0 },
  createScene: vi.fn(),
  addTurntable: vi.fn(),
  addToCart: vi.fn(),
  addToWishlist: vi.fn(),
  removeFromWishlist: vi.fn(),
  loadGlb: vi.fn(),
}));
vi.mock("next/navigation", () => ({ usePathname: () => "/shop", useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/lib/webgl", () => ({ canRun3D: () => mocks.can3D }));
vi.mock("@/lib/whenIdle", () => ({ whenIdle: (run: () => void) => { run(); return () => {}; } }));
vi.mock("@/three/fonts", () => ({ fontsReady: Promise.resolve() }));
vi.mock("@/three/printerScene", () => ({ createPrinterScene: mocks.createScene }));
vi.mock("@/three/turntable", () => ({ addTurntable: mocks.addTurntable, loadGlb: mocks.loadGlb }));
vi.mock("@/services/catalog", async (original) => ({
  ...(await original<typeof import("@/services/catalog")>()), addToCart: mocks.addToCart,
  addToWishlist: mocks.addToWishlist, removeFromWishlist: mocks.removeFromWishlist,
}));

import { Categories } from "@/components/home3d/Categories";
import { mapProduct } from "@/components/catalog/mapProduct";
import { ModelStudio } from "@/components/home3d/ModelStudio";
import { PrinterHero } from "@/components/home3d/PrinterHero";
import { ProductCard } from "@/components/catalog/ProductCard";
import { Toaster } from "@/components/ui/toast";
import { ApiError } from "@/services/api";
import type { Product, ProductVariant } from "@/services/catalog";

const variant = (id: number, over: Partial<ProductVariant> = {}): ProductVariant => ({
  id, sku: `SKU-${id}`, title: `Colour ${id} / 1 kg`, price_inr: "599.00", mrp_inr: "1299.00", gst_rate: "18.00",
  hsn_code: "3916", colour: `Colour ${id}`, colour_hex: `#0000${String(id).padStart(2, "0")}`, material: "PLA",
  is_active: true, stock_status: "in_stock", low_stock_count: null, ...over,
});
const product = (over: Partial<Product> = {}): Product => ({
  id: 1, name: "AVN Nexora PLA Matte Filament", slug: "pla-matte", product_type: "filament",
  brand_name: "AVN Nexora", brand_slug: "avn-nexora", category_name: "C", category_slug: "c",
  short_description: "", is_demo: true, is_bundle: false, bundle_discount_percent: "0.00", media: [],
  variants: Array.from({ length: 12 }, (_, index) => variant(index + 1)), ...over,
});

beforeEach(() => {
  mocks.can3D = true;
  mocks.createScene.mockReturnValue(mocks.scene);
  mocks.addTurntable.mockImplementation((_canvas, options) => {
    queueMicrotask(() => options.onReady());
    return mocks.view;
  });
  vi.stubGlobal("IntersectionObserver", class {
    constructor(private callback: (entries: { isIntersecting: boolean }[]) => void) {}
    observe() { this.callback([{ isIntersecting: true }]); }
    disconnect() {}
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

describe("product mapping", () => {
  it("keeps the MRP but takes no discount from it", () => {
    const [first] = mapProduct(product()).variants;
    expect(first).toMatchObject({ price: 599, gstRate: 18, mrp: 1299, discount: 0 });
  });

  it("keeps variants without a colour value and tells repeated colours apart", () => {
    const card = mapProduct(product({ variants: [
      variant(1, { colour: "Transparent", colour_hex: "" }),
      variant(2, { colour: "Red", title: "Red / 1 kg" }), variant(3, { colour: "Red", title: "Red / 5 kg" }),
    ] }));
    expect(card.variants.map(({ name, hex }) => [name, hex])).toEqual([
      ["Transparent", null], ["Red / 1 kg", "#000002"], ["Red / 5 kg", "#000003"],
    ]);
  });

  it("names the spool after the product and has no stand-in for other product types", () => {
    expect(mapProduct(product())).toMatchObject({ label: "PLA Matte", finish: "matte", model: "spool", ownBrand: true });
    expect(mapProduct(product({ product_type: "printer", brand_name: "Other" }))).toMatchObject({ model: null, ownBrand: false });
  });
});

describe("product card", () => {
  it("shows nine colours, then all of them", () => {
    render(<ProductCard product={product()} />);
    const colours = within(screen.getByRole("group", { name: /Colour of/ }));
    expect(colours.getAllByRole("button")).toHaveLength(10);
    fireEvent.click(colours.getByRole("button", { name: "Show 3 more colours" }));
    expect(colours.getAllByRole("button")).toHaveLength(12);
  });

  it("changes the 3D colour, SKU, price and stock with the swatch, and adds that variant to the cart", async () => {
    mocks.addToCart.mockResolvedValue({
      subtotal_inr: "2800.00", items: [{ line_id: 1, variant_id: 2, quantity: 4, line_total_inr: "2800.00", gst_rate: "18.00", image_url: "", product_type: "filament" }],
    });
    const { container } = render(<><ProductCard product={product({ min_order_quantity: 2, variants: [
      variant(1), variant(2, { price_inr: "700.00" }), variant(3, { stock_status: "out_of_stock" }),
    ] })} /><Toaster /></>);
    await screen.findByRole("img", { name: /in Colour 1/ });
    fireEvent.click(screen.getByRole("button", { name: "Colour 2" }));
    expect(mocks.view.setColor).toHaveBeenLastCalledWith("#000002");
    expect(container.querySelector("article")).toHaveAttribute("data-sku", "SKU-2");
    expect(screen.getByText("₹826")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Add to cart/ }));
    await screen.findByText(/^Added .+, Colour 2 successfully to the cart\.$/);
    expect(screen.getByText("4 of this in your cart. Cart total: ₹3,304")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View cart" })).toHaveAttribute("href", "/cart");
    expect(screen.getByRole("link", { name: "Checkout" })).toHaveAttribute("href", "/checkout");
    expect(mocks.addToCart).toHaveBeenCalledWith(2, 2);

    fireEvent.click(screen.getByRole("button", { name: "Colour 3, out of stock" }));
    expect(screen.getByText("Out of stock")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Add to cart/ })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /View details/ })).toHaveAttribute("href", "/products/pla-matte");
  });

  it("starts on the first colour in stock, even one past the ninth", () => {
    const variants = product().variants.map((item) => ({
      ...item, stock_status: item.id === 11 ? "in_stock" as const : "out_of_stock" as const,
    }));
    render(<ProductCard product={product({ variants })} />);
    expect(screen.getByRole("button", { name: "Colour 11" })).toHaveAttribute("aria-pressed", "true");
  });

  it("shows four colours in a narrow column, with the chosen one among them", () => {
    const variants = product().variants.map((item) => ({
      ...item, stock_status: item.id === 11 ? "in_stock" as const : "out_of_stock" as const,
    }));
    render(<ProductCard product={product({ variants })} compact />);
    const colours = within(screen.getByRole("group", { name: /Colour of/ }));
    expect(colours.getAllByRole("button")).toHaveLength(5);
    expect(colours.getByRole("button", { name: "Colour 11" })).toHaveAttribute("aria-pressed", "true");
    expect(colours.getByRole("button", { name: "Show 8 more colours" })).toBeInTheDocument();
  });

  it("sends the customer to the product page when it cannot tell the options apart by colour", () => {
    render(<ProductCard product={product({ variants: [
      variant(1, { colour: "", price_inr: "900.00", stock_status: "out_of_stock" }), variant(2, { colour: "", price_inr: "700.00" }),
    ] })} />);
    expect(screen.getByText("From")).toBeInTheDocument();
    expect(screen.getByText("₹826")).toBeInTheDocument();
    expect(screen.getByText("In stock")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Add to cart/ })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /View options/ })).toHaveAttribute("href", "/products/pla-matte");
  });

  it("saves the chosen colour to the wishlist, takes it off again, and asks a visitor to sign in", async () => {
    mocks.addToWishlist.mockResolvedValue([]);
    mocks.removeFromWishlist.mockResolvedValue(undefined);
    render(<ProductCard product={product()} />);
    const save = screen.getByRole("button", { name: /Save .* to wishlist/ });
    fireEvent.click(save);
    await waitFor(() => expect(save).toHaveAttribute("aria-pressed", "true"));
    expect(mocks.addToWishlist).toHaveBeenCalledWith(1);
    fireEvent.click(save);
    await waitFor(() => expect(save).toHaveAttribute("aria-pressed", "false"));
    expect(mocks.removeFromWishlist).toHaveBeenCalledWith(1);

    mocks.addToWishlist.mockRejectedValue(new ApiError("Authentication credentials were not provided.", 403));
    fireEvent.click(save);
    expect(await screen.findByRole("alert")).toHaveTextContent("Sign in to save products to your wishlist.");
    expect(screen.getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/login?next=%2Fshop");
  });

  it("shows a product's photo first, with the 3D view as an option", async () => {
    render(<ProductCard product={product({ image_url: "https://example.invalid/p.png" })} />);
    expect(screen.getByRole("img", { name: "AVN Nexora PLA Matte Filament" })).toBeInTheDocument();
    expect(mocks.addTurntable).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: /3D view/ }));
    await waitFor(() => expect(mocks.addTurntable).toHaveBeenCalled());
  });
});

describe("printer hero", () => {
  const links = [{ label: "Explore the shop", href: "/shop" }];

  it("never shows the poster while the printer loads, then takes colours, layers and pause", async () => {
    const { container, unmount } = render(
      <PrinterHero title="Print" links={links} colours={[{ name: "Red", hex: "#ff0000" }, { name: "Blue", hex: "#0000ff" }]}
        poster={<span role="img" aria-label="Poster" />} />
    );
    expect(screen.queryByRole("img", { name: "Poster" })).not.toBeInTheDocument();
    await waitFor(() => expect(container.querySelector('[data-hero3d="ready"]')).not.toBeNull());
    expect(screen.queryByRole("img", { name: "Poster" })).not.toBeInTheDocument();
    expect(mocks.createScene.mock.calls[0][1]).toMatchObject({ color: "#ff0000", part: "vase" });
    fireEvent.click(screen.getByRole("button", { name: "Blue" }));
    expect(mocks.scene.setColor).toHaveBeenLastCalledWith("#0000ff");
    fireEvent.click(screen.getByRole("button", { name: "Pause printing" }));
    expect(mocks.scene.setPlaying).toHaveBeenLastCalledWith(false);
    fireEvent.change(screen.getByRole("slider"), { target: { value: "40" } });
    expect(mocks.scene.setLayer).toHaveBeenLastCalledWith(40);
    unmount();
    expect(mocks.scene.destroy).toHaveBeenCalled();
  });

  it("keeps the poster and the links where 3D does not run", async () => {
    mocks.can3D = false;
    const { container } = render(<PrinterHero title="Print" links={links} poster={<span role="img" aria-label="Poster" />} />);
    await waitFor(() => expect(container.querySelector('[data-hero3d="off"]')).not.toBeNull());
    expect(mocks.createScene).not.toHaveBeenCalled();
    expect(screen.getByRole("img", { name: "Poster" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Explore the shop" })).toHaveAttribute("href", "/shop");
  });
});

describe("category cards", () => {
  it("shows the model set in Django admin, a .glb file, or only the picture", async () => {
    mocks.loadGlb.mockResolvedValue({ group: {} });
    render(<Categories id="c" title="Shop by category" items={[
      { label: "Filaments", href: "/categories/filaments", model: "spools" },
      { label: "Robots", href: "/categories/robots", model: "", glb: "https://example.invalid/robot.glb" },
      { label: "Pens", href: "/categories/pens", model: "" },
      { label: "Newer", href: "/categories/newer", model: "constructor" },
    ]} />);
    await waitFor(() => expect(mocks.addTurntable).toHaveBeenCalledTimes(2));
    expect(mocks.addTurntable.mock.calls.map(([, options]) => options.model)).toEqual(
      expect.arrayContaining(["spools", undefined]),
    );
    expect(mocks.loadGlb).toHaveBeenCalledExactlyOnceWith("https://example.invalid/robot.glb");
    expect(screen.getAllByRole("link")).toHaveLength(4);
  });

  it("keeps the picture when a .glb file cannot be loaded and there is no built-in model", async () => {
    mocks.loadGlb.mockRejectedValue(new Error("404"));
    render(<Categories id="c" title="T" items={[{ label: "Robots", href: "/r", glb: "https://example.invalid/robot.glb" }]} />);
    await waitFor(() => expect(mocks.loadGlb).toHaveBeenCalled());
    await act(async () => { await Promise.resolve(); });
    expect(mocks.addTurntable).not.toHaveBeenCalled();
  });
});

describe("model studio", () => {
  /** A 10 mm cube as ASCII STL. */
  function cube() {
    const p = [0, 10].flatMap((x) => [0, 10].flatMap((y) => [0, 10].map((z) => [x, y, z])));
    const faces = [[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]];
    const facets = faces.map((face) =>
      `facet normal 0 0 0\nouter loop\n${face.map((i) => `vertex ${p[i].join(" ")}`).join("\n")}\nendloop\nendfacet`);
    const text = `solid cube\n${facets.join("\n")}\nendsolid cube\n`;
    const file = new File([text], "cube.stl");
    // jsdom's File has no arrayBuffer().
    return Object.assign(file, { arrayBuffer: async () => new TextEncoder().encode(text).buffer });
  }

  it("measures an STL file even where 3D does not run, and rejects other files", async () => {
    mocks.can3D = false;
    render(<ModelStudio services={[{ label: "Corporate Orders", href: "/b2b" }]} />);
    const input = screen.getByLabelText("STL file");
    fireEvent.change(input, { target: { files: [new File(["x"], "part.obj")] } });
    expect(screen.getByRole("alert")).toHaveTextContent("not an STL file");
    fireEvent.change(input, { target: { files: [cube()] } });
    // Opening a file loads the real three.js, which takes seconds on a busy machine.
    expect(await screen.findByText("10.0 × 10.0 × 10.0 mm", {}, { timeout: 15_000 })).toBeInTheDocument();
    expect(screen.getByText("1.0 cm³")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toBeEmptyDOMElement();
    expect(screen.getByRole("link", { name: "Request a quote" })).toHaveAttribute("href", "/custom-print");
    expect(screen.getByRole("link", { name: "Corporate Orders" })).toHaveAttribute("href", "/b2b");
  }, 20_000);
});
