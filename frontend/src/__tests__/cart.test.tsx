import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import CartPage from "@/app/cart/page";
import { mockApi } from "@/test/mockApi";

const item = {
  line_id: 70, variant_id: 7, sku: "PLA-BLK", title: "Black", product_name: "PLA+ Filament", product_slug: "pla-plus",
  quantity: 2, unit_price_inr: "1299.00", gst_rate: "18.00", line_total_inr: "2598.00", stock_status: "in_stock",
};
const cart = (overrides: Partial<typeof item> = {}, subtotal = "2598.00") => ({
  cart_id: 1, items: [{ ...item, ...overrides }], subtotal_inr: subtotal, warnings: [] as string[],
});
const empty = { cart_id: 1, items: [], subtotal_inr: "0.00", warnings: [] };

afterEach(() => vi.unstubAllGlobals());

describe("cart page", () => {
  it("shows each product with its price, and the subtotal", async () => {
    mockApi([{ path: "/cart/", body: { ...cart(), warnings: ["DEMO price changed."] } }]);
    render(<CartPage />);
    const row = within(await screen.findByRole("list", { name: "Products in your cart" })).getByRole("listitem");
    expect(within(row).getByRole("link", { name: "PLA+ Filament" })).toHaveAttribute("href", "/products/pla-plus");
    expect(row).toHaveTextContent("₹1,532.82 incl. GST each");
    expect(row).toHaveTextContent("₹3,065.64");
    expect(screen.getByText("2 items")).toBeInTheDocument();
    expect(screen.getByText("DEMO price changed.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Proceed to Checkout" })).toHaveAttribute("href", "/checkout");
  });

  it("shows a picture of the product and the customer's own text", async () => {
    mockApi([{ path: "/cart/", body: cart({ image_url: "/bookmark.webp", product_type: "printed_product", personal_text: "Kavya" } as never) }]);
    render(<CartPage />);
    const row = await screen.findByRole("listitem");
    expect(row.querySelector("img")?.getAttribute("src")).toContain("bookmark.webp");
    expect(row).toHaveTextContent("Your text: Kavya");
  });

  it("changes and removes one text without touching the other", async () => {
    const kavya = { ...item, line_id: 71, personal_text: "Kavya", quantity: 1 };
    const ravi = { ...item, line_id: 72, personal_text: "Ravi", quantity: 1 };
    const both = { ...cart(), items: [kavya, ravi] };
    const calls = mockApi([
      { path: "/cart/", body: both },
      { method: "POST", path: "/cart/items/", body: { ...both, items: [kavya, { ...ravi, quantity: 2 }] } },
      { method: "DELETE", path: "/cart/items/7/", body: { ...both, items: [ravi] } },
    ]);
    render(<CartPage />);
    const [, second] = await screen.findAllByRole("listitem");
    fireEvent.click(within(second).getByRole("button", { name: "Increase quantity" }));
    await waitFor(() => expect(calls.find((call) => call.method === "POST")?.body).toEqual({ variant_id: 7, line_id: 72, quantity: 2 }));
    fireEvent.click(await screen.findByRole("button", { name: "Remove: PLA+ Filament, Black, Kavya" }));
    expect(await screen.findByText("PLA+ Filament “Kavya” removed from your cart.")).toBeInTheDocument();
    expect(vi.mocked(fetch).mock.calls.some(([url]) => String(url).endsWith("/cart/items/7/?line=71"))).toBe(true);
    expect(screen.getAllByRole("listitem")).toHaveLength(1);
  });

  it("does not mention GST when the seller charges none", async () => {
    mockApi([{ path: "/cart/", body: cart({ gst_rate: "0.00" }) }]);
    const { container } = render(<CartPage />);
    expect(await screen.findByText("Shipping is added at checkout.")).toBeInTheDocument();
    expect(container).not.toHaveTextContent(/GST/);
  });

  it("shows the delivery price for the cart's weight", async () => {
    mockApi([{ path: "/cart/", body: { ...cart({ gst_rate: "0.00" }), delivery_from_inr: "229.00" } }]);
    render(<CartPage />);
    expect(await screen.findByText("Delivery about ₹229 for this weight, confirmed at checkout.")).toBeInTheDocument();
  });

  it("changes the quantity and takes the new total from the server", async () => {
    const calls = mockApi([
      { path: "/cart/", body: cart() },
      { method: "POST", path: "/cart/items/", body: cart({ quantity: 3, line_total_inr: "3897.00" }, "3897.00") },
    ]);
    render(<CartPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Increase quantity" }));
    expect(await screen.findAllByText("₹4,598.46")).toHaveLength(2);
    expect(calls.find((call) => call.method === "POST")?.body).toEqual({ variant_id: 7, line_id: 70, quantity: 3 });
  });

  it("goes back to the old quantity when the server refuses the new one", async () => {
    mockApi([
      { path: "/cart/", body: cart() },
      { method: "POST", path: "/cart/items/", status: 400, body: { detail: "Only 2 left." } },
    ]);
    render(<CartPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Increase quantity" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Only 2 left.");
    expect(screen.getByRole("textbox", { name: "Quantity for PLA+ Filament, Black" })).toHaveValue("2");
  });

  it("removes a product, says so and shows the empty cart", async () => {
    mockApi([{ path: "/cart/", body: cart() }, { method: "DELETE", path: "/cart/items/7/", body: empty }]);
    render(<CartPage />);
    fireEvent.click(await screen.findByRole("button", { name: /^Remove/ }));
    expect(await screen.findByText("PLA+ Filament removed from your cart.")).toBeInTheDocument();
    expect(screen.getByText("Your cart is empty.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Shopping Cart" })).toHaveFocus();
  });

  it("asks a guest to sign in to save a product for later", async () => {
    mockApi([{ path: "/cart/", body: cart() }, { method: "POST", path: "/cart/items/7/save/", status: 401, body: { detail: "no" } }]);
    render(<CartPage />);
    fireEvent.click(await screen.findByRole("button", { name: /^Save for later/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Sign in to save an item for later.");
    expect(within(screen.getByRole("alert")).getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/login?next=/cart");
  });

  it("offers another try when the cart cannot be loaded", async () => {
    const calls = mockApi([{ path: "/cart/", status: 500, body: { detail: "DEMO failure" } }]);
    render(<CartPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("DEMO failure");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(calls.filter((call) => call.path === "/cart/")).toHaveLength(2));
  });
});
