import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import WishlistPage from "@/app/wishlist/page";
import { mockApi } from "@/test/mockApi";

const item = {
  variant_id: 7, sku: "PLA-BLK", title: "Black", product_name: "PLA+ Filament", product_slug: "pla-plus",
  price_inr: "1299.00", stock_status: "in_stock",
};
const list = { path: "/wishlist/", body: [item] };
const cart = { cart_id: 1, items: [], subtotal_inr: "0.00", warnings: [] };

afterEach(() => vi.unstubAllGlobals());

describe("wishlist page", () => {
  it("moves a product to the cart", async () => {
    const calls = mockApi([
      list,
      { method: "POST", path: "/cart/items/", body: cart },
      { method: "DELETE", path: "/wishlist/7/", body: {} },
    ]);
    render(<WishlistPage />);
    expect(await screen.findByText("₹1,299")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Move to cart" }));
    expect(await screen.findByText("Your wishlist is empty.")).toBeInTheDocument();
    expect(calls.find((call) => call.method === "POST")?.body).toEqual({ variant_id: 7, quantity: 1, add: true });
  });

  it("keeps the product and says why when the cart refuses it", async () => {
    mockApi([list, { method: "POST", path: "/cart/items/", status: 400, body: { detail: "Only 0 left." } }]);
    render(<WishlistPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Move to cart" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Only 0 left.");
    expect(screen.getByRole("link", { name: "PLA+ Filament" })).toBeInTheDocument();
  });

  it("cannot move a product that is out of stock", async () => {
    mockApi([{ ...list, body: [{ ...item, stock_status: "out_of_stock" }] }]);
    render(<WishlistPage />);
    expect(await screen.findByRole("button", { name: "Move to cart" })).toBeDisabled();
  });

  it("asks a guest to sign in", async () => {
    mockApi([{ path: "/wishlist/", status: 401, body: { detail: "no" } }]);
    render(<WishlistPage />);
    expect(await screen.findByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/login");
  });
});
