import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ComparePage from "@/app/compare/page";
import { Footer } from "@/components/layout/Footer";
import { Header } from "@/components/layout/Header";
import { StoreSearch } from "@/components/layout/StoreSearch";
import { RichText } from "@/components/ui/rich-text";
import { mockApi } from "@/test/mockApi";

vi.mock("next/navigation", () => ({ usePathname: () => "/" }));
beforeEach(() => {
  window.sessionStorage.clear();
  window.history.replaceState(null, "", "/");
});
afterEach(() => vi.unstubAllGlobals());

const product = (id: number, name: string, product_type = "filament") => ({
  id, name, slug: `p-${id}`, product_type, brand_name: "AVN Nexora", short_description: "", media: [], variants: [],
  image_url: "", thumbnail_url: "", min_price_inr: "1299.00",
});
const PLA = product(1, "PLA+");
const PETG = product(2, "PETG");
const PRINTER = product(3, "X1 Maker", "printer");

describe("compare page", () => {
  const open = (ids: string, products = [PLA, PETG, PRINTER]) => {
    window.history.replaceState(null, "", `/compare?ids=${ids}`);
    const calls = mockApi([
      { path: "/catalog/products/", body: { count: products.length, next: null, previous: null, results: products } },
      { path: "/catalog/compare/", body: {
        product_type: "filament",
        products: [PLA, PETG].map((item) => ({ ...item, brand: "AVN Nexora", gst_rate: item === PLA ? "18.00" : "0.00" })),
        attribute_rows: [{ code: "temp", name: "Nozzle", unit: "°C", values: ["210", ""] }],
      } },
    ]);
    render(<ComparePage />);
    return calls;
  };

  it("adds a product to the earlier choice and compares them", async () => {
    window.sessionStorage.setItem("avn-compare", "1");
    open("2");
    expect(await screen.findByRole("rowheader", { name: "Nozzle (°C)" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Your choice (2 of 4)" })).toBeInTheDocument();
    expect(window.location.search).toBe("?ids=1,2");
    expect(screen.getByText("₹1,532.82 incl. GST")).toBeInTheDocument();
    expect(screen.getByText("₹1,299")).toBeInTheDocument(); // the rate 0: GST is not mentioned
    fireEvent.click(screen.getByRole("button", { name: "Remove PLA+" }));
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(window.location.search).toBe("?ids=2");
  });

  it("can show only the rows that differ", async () => {
    window.history.replaceState(null, "", "/compare?ids=1,2");
    mockApi([
      { path: "/catalog/products/", body: { count: 2, next: null, previous: null, results: [PLA, PETG] } },
      { path: "/catalog/compare/", body: {
        product_type: "filament", products: [PLA, PETG].map((item) => ({ ...item, brand: "AVN Nexora", gst_rate: "0.00" })),
        attribute_rows: [{ code: "temp", name: "Nozzle", unit: "°C", values: ["210", "240"] }, { code: "fan", name: "Fan", unit: "%", values: ["100", "100"] }],
      } },
    ]);
    render(<ComparePage />);
    fireEvent.click(await screen.findByRole("checkbox", { name: "Show only the differences (1 of 2)" }));
    expect(screen.getByRole("rowheader", { name: "Nozzle (°C)" })).toBeInTheDocument();
    expect(screen.queryByRole("rowheader", { name: "Fan (%)" })).not.toBeInTheDocument();
  });

  it("starts again when the new product is of another kind", async () => {
    window.sessionStorage.setItem("avn-compare", "1,2");
    const calls = open("3");
    expect(await screen.findByText(/Only products of the same kind/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Your choice (1 of 4)" })).toBeInTheDocument();
    expect(calls.some((call) => call.path === "/catalog/compare/")).toBe(false);
  });

  it("offers another try when the products cannot be read", async () => {
    mockApi([{ path: "/catalog/products/", status: 503, body: {} }]);
    render(<ComparePage />);
    expect(await screen.findByRole("button", { name: "Try again" })).toBeInTheDocument();
  });
});

describe("search suggestions", () => {
  it("moves through them with the arrow keys", async () => {
    mockApi([{ path: "/catalog/search/suggestions/", body: {
      categories: [{ name: "Filaments", slug: "filaments" }], products: [{ name: "PLA+", slug: "pla", product_type: "filament" }],
    } }]);
    render(<StoreSearch />);
    const box = screen.getByRole("searchbox", { name: "Search products" });
    box.focus();
    fireEvent.change(box, { target: { value: "fil" } });
    const links = within(await screen.findByRole("list", { name: "Search suggestions" })).getAllByRole("link");
    fireEvent.keyDown(box, { key: "ArrowDown" });
    expect(links[0]).toHaveFocus();
    fireEvent.keyDown(links[0], { key: "ArrowUp" });
    expect(box).toHaveFocus();
    fireEvent.keyDown(box, { key: "Escape" });
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
  });

  it("says when nothing matches", async () => {
    mockApi([{ path: "/catalog/search/suggestions/", body: { categories: [], products: [] } }]);
    render(<StoreSearch />);
    const box = screen.getByRole("searchbox");
    fireEvent.focus(box);
    fireEvent.change(box, { target: { value: "zzz" } });
    expect(await screen.findByText("No suggestions for “zzz”.")).toBeInTheDocument();
  });
});

describe("mobile menu", () => {
  it("opens a group and closes it with Escape, without closing the menu", async () => {
    mockApi([]);
    render(<Header navigation={[{ label: "Shop", href: "/shop", children: [{ label: "Resins", href: "/categories/resins" }] }]} />);
    fireEvent.click(screen.getByRole("button", { name: "Toggle navigation" }));
    const menu = await screen.findByRole("dialog", { name: "Menu" });
    const group = within(menu).getByRole("button", { name: "Shop menu" });
    fireEvent.click(group);
    expect(within(menu).getByRole("link", { name: "Resins" })).toBeVisible();
    fireEvent.keyDown(group, { key: "Escape" });
    await waitFor(() => expect(group).toHaveAttribute("aria-expanded", "false"));
    expect(menu).toHaveAttribute("open");
  });
});

it("shows the company as the seller details give it", () => {
  vi.stubEnv("NEXT_PUBLIC_CONTACT_PHONE", "+91 00000 00000");
  render(<Footer company={{
    company_name: "DEMO Shop", email: "help@example.com", phone: "", city: "Bengaluru",
    address: "1 DEMO Road, Bengaluru", gstin: "", support_hours: "", social: [],
  }} />);
  expect(screen.getByRole("link", { name: "help@example.com" })).toHaveAttribute("href", "mailto:help@example.com");
  expect(screen.getByText("1 DEMO Road, Bengaluru")).toBeInTheDocument();
  expect(screen.getByText(/DEMO Shop$/)).toBeInTheDocument();
  expect(screen.queryByText("+91 00000 00000")).not.toBeInTheDocument();
  vi.unstubAllEnvs();
});

it("links only to the policies that are published", () => {
  render(<Footer published={["returns"]} />);
  expect(screen.getByRole("link", { name: "Returns & Refunds Policy" })).toHaveAttribute("href", "/legal/returns");
  expect(screen.queryByRole("link", { name: "Privacy Policy" })).not.toBeInTheDocument();
});

it("shows headings, lists, tables and links of staff text, and keeps HTML as plain text", () => {
  render(<RichText title="Returns" text={[
    "# Returns", "", "## How long", "**7 days** after [delivery](/legal/shipping).", "- unused", "- in the box", "",
    "| Item | Days |", "| --- | --- |", "| Filament | 7 |", "", "<b>x</b> [bad](javascript:alert(1))",
  ].join("\n")} />);
  expect(screen.queryByRole("heading", { name: "Returns" })).not.toBeInTheDocument(); // the page already has it
  expect(screen.getByRole("heading", { level: 2, name: "How long" })).toBeInTheDocument();
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
  expect(screen.getByRole("cell", { name: "Filament" })).toBeInTheDocument();
  expect(screen.getByText(/<b>x<\/b>/)).toBeInTheDocument();
  expect(screen.getAllByRole("link")).toHaveLength(1);
});
