import React from "react";
import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import CartPage from "@/app/cart/page";
import CheckoutPage from "@/app/checkout/page";
import { Header } from "@/components/layout/Header";
import { ThemeProvider } from "@/components/layout/ThemeProvider";
import { setOrderingPaused } from "@/lib/ordering";
import { getCartBadges } from "@/services/catalog";
import { mockApi } from "@/test/mockApi";

// One object, as in Next.js: a new one per render would run the page's effects again.
const router = vi.hoisted(() => ({ push: () => undefined, replace: () => undefined }));
vi.mock("next/navigation", () => ({
  useRouter: () => router, usePathname: () => "/checkout", useSearchParams: () => new URLSearchParams(),
}));

const badges = (ordering_paused: boolean) => ({
  path: "/cart/badges/", body: { authenticated: false, cart_count: 1, wishlist_count: 0, ordering_paused },
});
const cart = {
  path: "/cart/",
  body: {
    cart_id: 1, subtotal_inr: "599.00", warnings: [], delivery_from_inr: null,
    items: [{
      variant_id: 1, sku: "000001-01", title: "Jet Black", product_name: "PLA+", product_slug: "pla", quantity: 1,
      unit_price_inr: "599.00", gst_rate: "0.00", line_total_inr: "599.00", stock_status: "in_stock",
    }],
  },
};

afterEach(() => { act(() => setOrderingPaused(false)); vi.unstubAllGlobals(); });

describe("while ordering is paused", () => {
  it("shows a message instead of the checkout form", async () => {
    mockApi([badges(true)]);
    render(<CheckoutPage />);
    expect(await screen.findByText(/Ordering is paused/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Continue to review/ })).toBeNull();
  });

  it("keeps the cart but takes away the way to the checkout", async () => {
    mockApi([badges(true), cart]);
    render(<CartPage />);
    expect(await screen.findByRole("link", { name: "Proceed to Checkout" })).toBeInTheDocument();
    await act(async () => { await getCartBadges(); });
    expect(screen.queryByRole("link", { name: "Proceed to Checkout" })).toBeNull();
    expect(screen.getByText(/Your cart stays here/)).toBeInTheDocument();
    expect(screen.getByText("PLA+")).toBeInTheDocument();
  });

  it("says so above every page", async () => {
    mockApi([badges(true)]);
    render(<ThemeProvider><Header /></ThemeProvider>);
    expect(await screen.findByText(/Ordering is paused for now/)).toBeInTheDocument();
  });
});

it("changes nothing while ordering is open", async () => {
  mockApi([badges(false)]);
  render(<><ThemeProvider><Header /></ThemeProvider><CheckoutPage /></>);
  await act(async () => { await getCartBadges(); });
  expect(screen.queryByText(/Ordering is paused/)).toBeNull();
  expect(screen.getByRole("button", { name: /Continue to review/ })).toBeInTheDocument();
});
