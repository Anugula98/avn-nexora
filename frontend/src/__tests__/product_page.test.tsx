import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BuyBar } from "@/components/catalog/BuyBar";
import { PrintSettings } from "@/components/catalog/PrintSettings";
import { ProductCard } from "@/components/catalog/ProductCard";
import { ProductChoice } from "@/components/catalog/ProductChoice";
import { ProductDescription } from "@/components/catalog/ProductDescription";
import { ProductInteractive } from "@/components/catalog/ProductInteractive";
import { KeyFacts, KeyFeatures, PrinterFit } from "@/components/catalog/ProductSections";
import { ProductTabs } from "@/components/catalog/ProductTabs";
import { RecentlyViewed } from "@/components/catalog/RecentlyViewed";
import { SpecTables } from "@/components/catalog/SpecTables";
import { commonQuestions, featureLines, featuresOf, packLine, printSettings, quickFacts, specTables } from "@/lib/productDetails";
import { pickSuggestions } from "@/lib/suggestions";
import type { Product, ProductAttribute, ProductVariant } from "@/services/catalog";
import { mockApi } from "@/test/mockApi";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const variant = (id: number, colour: string, changes: Partial<ProductVariant> = {}): ProductVariant => ({
  id, colour, title: `${colour} / 1 kg`, sku: `TPU-${id}`, colour_hex: "", price_inr: "1499.00", mrp_inr: "3299.00", gst_rate: "0.00",
  hsn_code: "3916", material: "TPU", is_active: true, stock_status: "in_stock", low_stock_count: null, ...changes,
});
const picture = (id: number, variant_id: number, alt_text: string, changes = {}) => ({
  id, variant_id, alt_text, image_url: `/${id}.webp`, thumb_url: "", medium_url: "", is_primary: false, is_illustration: true, role: "gallery", ...changes,
});
const attribute = (code: string, name: string, value: string, unit = "", changes: Partial<ProductAttribute> = {}): ProductAttribute =>
  ({ code, name, value, unit, data_type: "text", source: "product", ...changes });
const range = { data_type: "range", scale_min: 0, scale_max: 200 };
const tpu: Product = {
  id: 5, name: "TPU 95A", slug: "tpu", product_type: "filament", brand_name: "AVN Nexora", brand_slug: "avn", category_name: "TPU",
  category_slug: "tpu", short_description: "Bends", is_demo: false, is_bundle: false, bundle_discount_percent: "0", lead_time_days: 2,
  warranty_months: 0, delivery_from_inr: "99.00", description: "First.\n\nSecond.", description_heading: "Made to bend",
  variants: [variant(1, "White"), variant(2, "Red", { price_inr: "1599.00" }), variant(3, "Black", { stock_status: "out_of_stock" })],
  media: [
    picture(1, 1, "White spool"), picture(2, 1, "White cover", { role: "lifestyle" }),
    picture(3, 2, "Red spool", { is_illustration: false }), picture(4, 2, "Red cover", { role: "lifestyle" }),
  ],
  grouped_specifications: [
    { code: "technical-specifications", name: "Technical", position: 1, attributes: [
      attribute("diameter", "Diameter", "1.75", "mm"), attribute("spool_weight", "Spool weight", "1000", "g"),
    ] },
    { code: "print-settings", name: "Print settings", position: 2, attributes: [
      attribute("nozzle_temperature", "Nozzle", "210-240", "°C", { ...range, scale_min: 180, scale_max: 300 }),
      attribute("max_print_speed", "Print speed", "0-50", "mm/s", range),
      attribute("cooling_fan", "Part cooling fan", "100-100", "%", { ...range, scale_max: 100 }),
      attribute("drying", "Drying", "4 hours at 60 °C"),
    ] },
    { code: "material-properties", name: "Material", position: 3, attributes: [attribute("diameter_tolerance", "Tolerance", "0.03 mm")] },
    { code: "compatibility", name: "Compatibility", position: 4, attributes: [attribute("ams", "AMS", "true", "", { data_type: "boolean" })] },
  ],
};
const page = (product = tpu) => render(
  <ProductChoice product={product}>
    <ProductInteractive product={product} /><ProductDescription /><SpecTables /><BuyBar />
  </ProductChoice>,
);
/** The value beside a name in the specifications. */
const spec = (name: string) => screen.queryByText(name, { selector: "dt" })?.nextElementSibling?.textContent;
const buy = () => screen.getByRole("region", { name: "Product" });

beforeEach(() => {
  window.history.replaceState(null, "", "/products/tpu");
  mockApi([{ path: "/catalog/products/tpu/", networkError: true }]);
  push.mockClear();
});
afterEach(() => vi.restoreAllMocks());

describe("product page", () => {
  it("writes 3D preview on the render of a printed product, on its page and its card, but not on a photo", () => {
    const media = [picture(9, 0, "Vase", { variant_id: null, is_primary: true })];
    const vase = { ...tpu, product_type: "printed_product", media } as Product;
    const { unmount } = page(vase);
    expect(screen.getByText("3D preview")).toBeInTheDocument();
    unmount();
    const card = render(<ProductCard product={vase} />);
    expect(screen.getByText("3D preview")).toBeInTheDocument();
    card.rerender(<ProductCard product={{ ...vase, media: [{ ...media[0], is_illustration: false }] }} />);
    expect(screen.queryByText("3D preview")).toBeNull();
    card.rerender(<ProductCard product={{ ...vase, product_type: "filament" }} />);
    expect(screen.queryByText("3D preview")).toBeNull();
  });

  it("changes pictures, price, SKU, description picture and address with the colour", () => {
    page();
    expect(within(buy()).getByText("₹1,499")).toBeInTheDocument();
    expect(within(buy()).getByText("MRP ₹3,299 (incl. of all taxes)")).toBeInTheDocument();
    expect(within(buy()).queryByText(/You save/)).not.toBeInTheDocument(); // it never cost more
    expect(within(buy()).getByText("1 kg spool, 1.75 mm. Delivery from ₹99.")).toBeInTheDocument();
    expect(screen.getByText(/Pictures are 3D illustrations/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Red" }));
    expect(screen.getByRole("button", { name: "Red" })).toHaveAttribute("aria-pressed", "true");
    expect(within(buy()).getByText("₹1,599")).toBeInTheDocument();
    expect(screen.queryByAltText("White spool")).not.toBeInTheDocument();
    expect(screen.getAllByAltText("Red spool")).toHaveLength(2); // the page and the enlarged view
    expect(screen.queryByText(/Pictures are 3D illustrations/)).not.toBeInTheDocument(); // this one is a photo
    expect(within(screen.getByRole("region", { name: "Made to bend" })).getByAltText("Red cover")).toBeInTheDocument();
    expect(spec("SKU")).toBe("TPU-2");
    expect(window.location.search).toBe("?sku=TPU-2");
  });

  it("moves through the pictures and keeps the place in another colour", () => {
    page();
    fireEvent.click(screen.getByRole("button", { name: "Previous picture" }));
    expect(screen.getByRole("button", { name: "White cover" })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("button", { name: "Red" }));
    expect(screen.getByRole("button", { name: "Red cover" })).toHaveAttribute("aria-pressed", "true");
  });

  it("opens the colour of the address", () => {
    window.history.replaceState(null, "", "/products/tpu?sku=TPU-2");
    page();
    expect(screen.getByRole("button", { name: "Red" })).toHaveAttribute("aria-pressed", "true");
  });

  it("asks for an email in place of buying and delivery when the colour is sold out", async () => {
    const calls = mockApi([
      { path: "/catalog/products/tpu/", networkError: true },
      { method: "POST", path: "/catalog/stock-alerts/", status: 201, body: { status: "saved" } },
    ]);
    page();
    fireEvent.click(screen.getByRole("button", { name: "Black, out of stock" }));
    expect(screen.getByRole("heading", { name: "Black is out of stock" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Add to cart|Buy now|Check/ })).not.toBeInTheDocument();
    expect(screen.queryByText(/Ready to send/)).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Notify me" })).toHaveAttribute("href", "#notify");

    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "buyer@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Notify me" }));
    expect(await screen.findByText("Done. We’ll email you when Black is back.")).toBeInTheDocument();
    expect(calls.filter((call) => call.method === "POST")).toHaveLength(1);
  });

  it("shows why a request was not saved", async () => {
    mockApi([
      { path: "/catalog/products/tpu/", networkError: true },
      { method: "POST", path: "/catalog/stock-alerts/", status: 429, body: { detail: "Too many requests." } },
    ]);
    page();
    fireEvent.click(screen.getByRole("button", { name: "Black, out of stock" }));
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "buyer@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Notify me" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Too many requests.");
    expect(screen.getByRole("button", { name: "Notify me" })).toBeEnabled();
  });

  it("checks a PIN code: too short, good, not served and no connection", async () => {
    const estimate = { pin_code: "560100", serviceable: true, reason: "", estimated_days: 5, expected_delivery_date: "2026-12-28", shipping_inr: "99.00", carrier: "" };
    const answer = async (response: object, pin: string, text: string | RegExp) => {
      mockApi([{ path: "/catalog/products/tpu/", networkError: true }, { path: "/shipping/estimate/", ...response }]);
      fireEvent.change(screen.getByLabelText("Deliver to PIN code"), { target: { value: pin } });
      fireEvent.click(screen.getByRole("button", { name: "Check" }));
      expect(await screen.findByText(text)).toHaveAttribute("role", "status");
    };
    page();
    await answer({}, "123", "Enter all 6 digits of your PIN code.");
    await answer({ body: estimate }, "560100", "Arrives by 28 Dec 2026 (5 days). Shipping ₹99.");
    await answer({ body: { ...estimate, serviceable: false, reason: "PIN code 000000 not serviceable." } }, "000000", "PIN code 000000 not serviceable.");
    await answer({ networkError: true }, "560100", /Could not reach the server/);
  });

  it("goes to the checkout with Buy now", async () => {
    mockApi([
      { path: "/catalog/products/tpu/", networkError: true },
      { method: "POST", path: "/cart/items/", status: 201, body: {} },
    ]);
    page();
    fireEvent.click(screen.getByRole("button", { name: "Buy now" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/checkout"));
  });

  it("shows all of many colours at once, with the chosen name above and sold-out ones named", () => {
    const many = Array.from({ length: 30 }, (_, index) =>
      variant(index + 1, `Colour ${index + 1}`, index === 1 ? { stock_status: "out_of_stock" } : {}));
    window.history.replaceState(null, "", "/products/tpu?sku=TPU-30");
    page({ ...tpu, variants: many, media: [] });
    const group = screen.getByRole("group", { name: "Colour" });
    expect(within(group).getAllByRole("button")).toHaveLength(30);
    expect(within(group).getByText("Colour 30")).toBeInTheDocument();
    expect(within(group).getByRole("button", { name: "Colour 30" })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(within(group).getByRole("button", { name: "Colour 2, out of stock" }));
    expect(screen.getByRole("heading", { name: "Colour 2 is out of stock" })).toBeInTheDocument();
  });

  it("opens one section at a time, and the section that a link names", async () => {
    render(
      <>
        <a href="#two">Go to two</a>
        <ProductTabs items={["one", "two"].map((id) => ({ id, label: `Tab ${id}`, hint: "", icon: null, content: `Text ${id}` }))} />
      </>,
    );
    const tab = (name: string) => screen.getByRole("button", { name });
    expect(tab("Tab one")).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Text one")).toBeVisible();
    expect(document.getElementById("two")).toHaveAttribute("hidden");
    fireEvent.click(screen.getByRole("link", { name: "Go to two" }));
    await waitFor(() => expect(tab("Tab two")).toHaveAttribute("aria-expanded", "true"));
    expect(document.getElementById("one")).toHaveAttribute("hidden");
    fireEvent.click(tab("Tab two"));
    expect(tab("Tab two")).toHaveAttribute("aria-expanded", "false");
    expect(document.getElementById("two")).toHaveAttribute("hidden");
  });

  it("shows one group of the specifications at a time when asked", () => {
    page();
    fireEvent.click(screen.getByRole("button", { name: "Material" }));
    expect(spec("Diameter")).toBe("1.75 mm ± 0.03 mm");
    expect(spec("SKU")).toBeUndefined();
    fireEvent.click(screen.getByRole("button", { name: "All" }));
    expect(spec("SKU")).toBe("TPU-1");
  });

  it("has no colour choice or empty parts for a plain product", () => {
    const plain = {
      ...tpu, product_type: "accessory", media: [], description: "", description_heading: "", grouped_specifications: [],
      variants: [variant(1, "", { title: "Standard", mrp_inr: null, hsn_code: "" })],
    };
    page(plain);
    expect(screen.queryByRole("group", { name: /Colour|Option/ })).not.toBeInTheDocument();
    expect(screen.queryByText(/You save|MRP/)).not.toBeInTheDocument();
    for (const name of ["HSN", "Colour", "Pack size"]) expect(spec(name)).toBeUndefined();
    expect(printSettings(plain)).toEqual([]);
    const { container } = render(<KeyFacts facts={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("lets a buyer choose size and finish apart, with the weight of that size", () => {
    const sized = (id: number, title: string, weight_grams: number | null) =>
      variant(id, "", { title, sku: `K-${id}`, weight_grams });
    page({
      ...tpu, product_type: "printed_product", media: [], weight_grams: 250, variants: [
        sized(1, "10 cm / Unpainted", 150), sized(2, "10 cm / Hand painted", 150),
        sized(3, "15 cm / Unpainted", null), sized(4, "15 cm / Hand painted", null), sized(5, "20 cm / Unpainted", 420),
      ],
    });
    const press = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
    const pressed = (group: string) => within(screen.getByRole("group", { name: group })).getByRole("button", { pressed: true });
    expect(pressed("Size")).toHaveTextContent("10 cm");
    press("Hand painted");
    press("15 cm");
    expect(pressed("Finish")).toHaveTextContent("Hand painted");
    expect(spec("SKU")).toBe("K-4");
    expect(spec("Shipping weight")).toBe("250 g");
    expect(spec("Size and finish")).toBe("15 cm, Hand painted");
    expect(spec("Pack size")).toBeUndefined();
    press("20 cm"); // not made hand painted
    expect(pressed("Finish")).toHaveTextContent("Unpainted");
    expect(spec("Shipping weight")).toBe("420 g");
  });

  it("names the origin and the manufacturer, and leaves out what is empty", () => {
    page({ ...tpu, country_of_origin: "India", manufacturer: "AVN Nexora, Bengaluru", packer_importer: "" });
    expect(spec("Country of origin")).toBe("India");
    expect(spec("Manufacturer")).toBe("AVN Nexora, Bengaluru");
    expect(screen.queryByText("Packed or imported by")).not.toBeInTheDocument();
  });

  it("does not show one colour's picture under another colour", () => {
    page({ ...tpu, product_type: "printed_product", media: [
      picture(7, 0, "Main", { variant_id: null, is_primary: true, image_url: "/white.webp" }),
      picture(8, 1, "White vase", { image_url: "/white.webp" }), picture(9, 2, "Red vase", { image_url: "/red.webp" }),
    ] });
    expect(screen.queryByRole("group", { name: "Pictures" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Red" }));
    expect(screen.getByRole("img", { name: "Red vase" })).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Pictures" })).not.toBeInTheDocument();
  });

  it("says that a printed-to-order product is made after the order", () => {
    page({ ...tpu, made_to_order: true, lead_time_days: 5 });
    expect(screen.getByText("Printed after you order. Ready to send in 5 business days.")).toBeInTheDocument();
    expect(screen.queryByText(/^In stock/)).not.toBeInTheDocument();
  });
});

describe("personalised product", () => {
  const bookmark = { ...tpu, personal_text_label: "Name on the bookmark", personal_text_max: 12 };

  it("asks for the text before it goes into the cart, and sends it", async () => {
    const calls = mockApi([{ method: "POST", path: "/cart/items/", body: { items: [] } }]);
    page(bookmark);
    const box = screen.getByLabelText("Name on the bookmark");
    expect(box).toHaveAttribute("maxlength", "12");
    fireEvent.click(within(screen.getByRole("region", { name: "Product" })).getByRole("button", { name: "Add to cart" }));
    expect(screen.getByText("Write the text first.")).toBeInTheDocument();
    expect(box).toHaveFocus();
    expect(calls.some((call) => call.method === "POST")).toBe(false);
    fireEvent.change(box, { target: { value: " Kavya " } });
    expect(screen.queryByText("Write the text first.")).toBeNull();
    fireEvent.click(within(screen.getByRole("region", { name: "Product" })).getByRole("button", { name: "Add to cart" }));
    await waitFor(() => expect(calls.find((call) => call.path === "/cart/items/")?.body).toEqual({ variant_id: 1, quantity: 1, personal_text: "Kavya", add: true }));
  });

  it("has a card that leads to the product page, not straight into the cart", () => {
    render(<ProductCard product={bookmark} />);
    expect(screen.getByRole("link", { name: /Personalise/ })).toHaveAttribute("href", expect.stringContaining("/products/tpu"));
    expect(screen.queryByRole("button", { name: /Add/ })).toBeNull();
  });

  it("shows no text box for other products", () => {
    page();
    expect(screen.queryByRole("textbox", { name: "Name on the bookmark" })).toBeNull();
  });
});

describe("product details", () => {
  it("places the print settings on their scales", () => {
    const [nozzle, speed, fan, drying] = printSettings(tpu);
    expect(nozzle).toMatchObject({ value: "210–240 °C", bar: { start: 25, length: 25, from: "180 °C", to: "300 °C" } });
    expect(speed).toMatchObject({ value: "Up to 50 mm/s", bar: { start: 0, length: 25, from: "0", to: "200 mm/s" } });
    expect(fan).toMatchObject({ value: "100%", bar: { start: 0, length: 100, from: "Off", to: "Full" } });
    expect(drying).toMatchObject({ value: "4 hours at 60 °C", bar: null });
  });

  it("reads settings that are plain text in other groups, as the shop's import writes them", () => {
    const product: Product = { ...tpu, grouped_specifications: [
      { code: "printing-performance", name: "Printing Performance", position: 1, attributes: [
        attribute("max_print_speed", "Max print speed", "Up to 100 mm/s (outer walls 50 mm/s for the most shine)"),
        attribute("cooling_fan", "Part cooling fan", "0–20%"), attribute("printing_difficulty", "Printing difficulty", "Easy"),
      ] },
      { code: "temperature-specifications", name: "Temperature", position: 2, attributes: [
        attribute("nozzle_temperature", "Nozzle temperature", "210–240 °C"),
        attribute("bed_temperature", "Bed temperature", "30–60 °C (heated bed optional)"), attribute("heat_resistance", "Heat resistance", "60 °C"),
      ] },
    ] };
    const settings = printSettings(product);
    expect(settings.map(({ name, value, note }) => [name, value, note])).toEqual([
      ["Nozzle temperature", "210–240 °C", ""], ["Bed temperature", "30–60 °C", "heated bed optional"],
      ["Max print speed", "Up to 100 mm/s", "outer walls 50 mm/s for the most shine"], ["Part cooling fan", "0–20%", ""],
    ]);
    expect(settings.map(({ bar }) => bar)).toEqual([
      { start: 25, length: 25, from: "180 °C", to: "300 °C" }, { start: 25, length: 25, from: "0 °C", to: "120 °C" },
      { start: 0, length: expect.closeTo(33.3, 1), from: "0", to: "300 mm/s" }, { start: 0, length: 20, from: "Off", to: "Full" },
    ]);
    const printing = specTables(product, product.variants[0]).find((table) => table.name === "Printing");
    expect(printing?.rows.map((row) => row.name)).toEqual(["Printing difficulty", "Heat resistance"]); // nothing twice

    // Words without a number stay words, and a printer's own speed is not a print setting.
    const only = (value: string) => ({ ...product, grouped_specifications: [{ code: "x", name: "X", position: 1, attributes: [attribute("max_print_speed", "Speed", value)] }] });
    expect(printSettings(only("Slow"))).toEqual([{ code: "max_print_speed", name: "Speed", value: "Slow", note: "", bar: null }]);
    expect(printSettings({ ...only("Up to 500 mm/s"), product_type: "printer" })).toEqual([]);
  });

  it("puts every specification into one of three tables", () => {
    const tables = specTables(tpu, tpu.variants[0]);
    expect(tables.map((table) => table.name)).toEqual(["Material", "Product details"]);
    const rows = Object.fromEntries(tables.flatMap((table) => table.rows).map((row) => [row.name, row.value]));
    expect(rows).toEqual({
      Material: "TPU", Diameter: "1.75 mm ± 0.03 mm", "Pack size": "1 kg", Colour: "White", SKU: "TPU-1", HSN: "3916",
      Brand: "AVN Nexora", "Spool weight": "1000 g", AMS: "Yes", Warranty: "No warranty period",
    });
  });

  it("takes the quick facts and common questions from the specifications, for filament only", () => {
    const product: Product = { ...tpu, grouped_specifications: [{ code: "x", name: "X", position: 1, attributes: [
      attribute("nozzle_temperature", "Nozzle temperature", "200–220 °C"), attribute("max_print_speed", "Max print speed", "Up to 300 mm/s"),
      attribute("bed_temperature", "Bed temperature", "Warm"), attribute("heat_resistance", "Heat resistance", "60 °C"),
      attribute("bambu_ams", "Bambu Lab AMS", "works with all AMS units"),
    ] }] };
    expect(quickFacts(product).map(({ name, value, section }) => [name, value, section])).toEqual([
      ["Nozzle", "200–220 °C", "print-settings"], ["Max speed", "300 mm/s", "print-settings"], ["Heat up to", "60 °C", "specifications"],
    ]);
    expect(commonQuestions(product)).toEqual([
      { question: "Does it work with Bambu Lab AMS?", answer: "Works with all AMS units." },
      { question: "What bed temperature should I use?", answer: "Warm." },
    ]);
    expect(quickFacts({ ...product, product_type: "printer" })).toEqual([]);
    expect(commonQuestions({ ...product, product_type: "printer" })).toEqual([]);
  });

  it("names a pack of several spools", () => {
    expect(packLine(tpu, variant(1, "Black", { title: "Black / 10 x 1 kg" }))).toBe("10 x 1 kg spools, 1.75 mm");
    expect(packLine({ ...tpu, product_type: "printer" }, variant(1, "", { title: "Standard" }))).toBe("");
  });

  it("copies the settings and says when it cannot", async () => {
    const writeText = vi.fn().mockResolvedValueOnce(undefined).mockRejectedValueOnce(new Error("no"));
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    render(<PrintSettings name="TPU 95A" settings={printSettings(tpu).slice(0, 2)} />);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Copy settings" })));
    expect(writeText).toHaveBeenCalledWith("TPU 95A\nNozzle: 210–240 °C\nPrint speed: Up to 50 mm/s");
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Copied" })));
    expect(screen.getByRole("status")).toHaveTextContent("Could not copy the settings.");
    vi.unstubAllGlobals();
  });

  it("says in words what works and what needs care", () => {
    render(<PrinterFit lines={[{ kind: "works", title: "Brass nozzle", note: "" }, { kind: "warning", title: "AMS", note: "Not recommended." }]} />);
    expect(screen.getByText("Brass nozzle")).toHaveTextContent("Works: Brass nozzle");
    expect(screen.getByText("AMS")).toHaveTextContent("Take care: AMS");
  });
});

describe("features", () => {
  it("reads HTML and plain text as the same plain lines", () => {
    const lines = ["Hardness: 95A", "Bends & springs back", "Below 60 °C"];
    expect(featureLines("- Hardness: 95A\r\n• Bends & springs back\n\nBelow 60 °C\nBelow 60 °C")).toEqual(lines);
    expect(featureLines("<ul><li><b>Hardness:</b>\n 95A</li><li>Bends &amp; springs back</li></ul><p>Below 60&nbsp;&deg;C</p><script>alert(1)</script>")).toEqual(lines);
    expect(featureLines("Works with < 0.4 mm and > 0.2 mm")).toEqual(["Works with < 0.4 mm and > 0.2 mm"]);
    expect(featureLines("1.75 mm &plusmn; 0.03 mm, 210&ndash;240 &#176;C, it&#x27;s &unknown; &#99999999;")).toEqual(["1.75 mm ± 0.03 mm, 210–240 °C, it's &unknown; &#99999999;"]);
    expect(featureLines(undefined)).toEqual([]);
  });

  it("shows five highlights beside the price and the others with the key features", () => {
    const product = { ...tpu, highlights: ["One", "Two", "Three", "Four", "Five", "Six"], key_features: "Two\nHardness: 95A" };
    page(product);
    expect(within(screen.getByRole("list", { name: "Highlights" })).getAllByRole("listitem").map((item) => item.textContent))
      .toEqual(["One", "Two", "Three", "Four", "Five"]);
    const { features } = featuresOf(product);
    expect(features).toEqual(["Hardness: 95A", "Six"]); // "Two" is already beside the price
    render(<KeyFeatures lines={features} />);
    expect(within(screen.getByRole("region", { name: "Key features" })).getByText("Hardness").tagName).toBe("STRONG");
  });

  it("shows no list without highlights", () => {
    page();
    expect(screen.queryByRole("list", { name: "Highlights" })).not.toBeInTheDocument();
  });
});

describe("suggestions", () => {
  const item = (id: number, product_type = "filament", stock_status: ProductVariant["stock_status"] = "in_stock"): Product =>
    ({ ...tpu, id, slug: `p${id}`, name: `Product ${id}`, product_type, variants: [variant(id * 10, "Red", { stock_status })] });
  const ids = (products: Product[]) => products.map((product) => product.id);

  it("fills the rows without the product itself or repeats, what can be bought first", () => {
    const same = [tpu, item(11), item(12, "filament", "out_of_stock"), item(13), item(11), item(14), item(15), item(16, "filament", "out_of_stock"), item(17)];
    const other = [[item(21, "accessory"), item(22, "accessory")], [], [item(31, "spare_part", "out_of_stock")]];
    const { related, more } = pickSuggestions(tpu, same, other);
    expect(ids(related)).toEqual([11, 13, 14, 15]);
    expect(ids(more)).toEqual([21, 22, 17, 12, 16]);
    expect(pickSuggestions(tpu, [tpu], [])).toEqual({ related: [], more: [] });
  });

  it("shows the products opened before, newest first, and skips one that is gone", async () => {
    window.sessionStorage.setItem("avn-viewed", JSON.stringify(["tpu", "p1", "gone", "p2"]));
    mockApi([{ path: "/catalog/products/p1/", body: item(1) }, { path: "/catalog/products/p2/", body: item(2) }]);
    render(<RecentlyViewed slug="tpu" />);
    const row = await screen.findByRole("region", { name: "Recently viewed" });
    expect(within(row).getAllByRole("heading", { level: 3 }).map((title) => title.textContent)).toEqual(["Product 1", "Product 2"]);
    expect(JSON.parse(window.sessionStorage.getItem("avn-viewed")!)).toEqual(["tpu", "p1", "gone", "p2"]);
  });

  it("shows nothing on the first product or when the stored list is broken", async () => {
    window.sessionStorage.setItem("avn-viewed", "{broken");
    const { container } = render(<RecentlyViewed slug="tpu" />);
    await waitFor(() => expect(window.sessionStorage.getItem("avn-viewed")).toBe('["tpu"]'));
    expect(container).toBeEmptyDOMElement();
  });
});
