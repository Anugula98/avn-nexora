import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import CartPage from "@/app/cart/page";
import { mockApi, type MockRoute } from "@/test/mockApi";

const empty = { cart_id: 1, items: [], subtotal_inr: "0.00", warnings: [] };
const back = {
  ...empty, subtotal_inr: "599.00",
  items: [{
    line_id: 70, variant_id: 7, sku: "PLA-BLK", title: "Black", product_name: "PLA+ Filament", product_slug: "pla-plus",
    quantity: 2, unit_price_inr: "599.00", gst_rate: "0.00", line_total_inr: "1198.00", stock_status: "in_stock",
  }],
};
const order = {
  order_number: "AVN-1", status: "pending_payment", total_inr: "1297.00", can_pay_online: true, lookup_token: "TOKEN-1",
  customer_email: "buyer@demo.invalid", shipping_address: null, lines: [{ id: 1, variant_id: 7, name: "PLA+ Filament", quantity: 2 }],
};
const page = (found: object | null, ...more: MockRoute[]) => {
  const calls = mockApi([{ path: "/cart/", body: empty }, { path: "/orders/unpaid/", body: { order: found } }, ...more]);
  render(<CartPage />);
  return calls;
};
const change = async () => fireEvent.click(await screen.findByRole("button", { name: "Change order" }));
const BACK = { method: "POST", path: "/orders/unpaid/back-to-cart/" };

afterEach(() => vi.unstubAllGlobals());

describe("an unpaid order on the cart page", () => {
  it("can still be paid", async () => {
    const calls = page(order, {
      method: "POST", path: "/payments/orders/AVN-1/initiate/",
      body: { provider_order_id: "order_1", amount_paise: 129700, currency: "INR", status: "created", checkout_key: "fake_e2e" },
    });
    expect(await screen.findByRole("heading", { name: "This order is not paid yet" })).toBeInTheDocument();
    expect(screen.getByText(/Order AVN-1: 2 × PLA\+ Filament/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Pay now, ₹1,297" }));
    expect(await screen.findByRole("button", { name: "Simulate successful payment" })).toBeInTheDocument();
    // A guest has no account: the order's code opens the payment.
    expect(calls.find((call) => call.method === "POST")?.body).toEqual({ token: "TOKEN-1" });
  });

  it("goes back to the cart", async () => {
    const calls = page(order, { ...BACK, body: { cart: back, missed: [] } });
    await change();
    expect(await screen.findByText("Order AVN-1 is cancelled and its products are back in your cart.")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Products in your cart" })).toHaveTextContent("PLA+ Filament");
    expect(screen.queryByRole("button", { name: /Pay now/ })).not.toBeInTheDocument();
    expect(calls.find((call) => call.method === "POST")?.body).toEqual({ order_number: "AVN-1" });
  });

  it("names what could not go back", async () => {
    page(order, { ...BACK, body: { cart: empty, missed: ["PLA+ Filament"] } });
    await change();
    expect(await screen.findByText(/Not back in your cart: PLA\+ Filament/)).toBeInTheDocument();
  });

  it("is left alone when it was paid in the meantime", async () => {
    page(order, { ...BACK, status: 409, body: { detail: "This order no longer waits for payment, so it was not changed." } });
    await change();
    expect(await screen.findByRole("alert")).toHaveTextContent("it was not changed");
    expect(screen.queryByRole("button", { name: "Change order" })).not.toBeInTheDocument();
  });

  it("offers no change for a custom print", async () => {
    page({ ...order, lines: [{ id: 1, variant_id: null, name: "Custom print", quantity: 1 }] });
    expect(await screen.findByRole("button", { name: /Pay now/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Change order" })).not.toBeInTheDocument();
  });

  it("shows nothing without one", async () => {
    const calls = page(null);
    expect(await screen.findByText("Your cart is empty.")).toBeInTheDocument();
    await waitFor(() => expect(calls.some((call) => call.path === "/orders/unpaid/")).toBe(true));
    expect(screen.queryByText("This order is not paid yet")).not.toBeInTheDocument();
  });
});
