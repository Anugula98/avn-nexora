import React from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import CheckoutPage from "@/app/checkout/page";
import type { Schema } from "@/services/contract/agreement";
import { mockApi } from "@/test/mockApi";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }), usePathname: () => "/checkout" }));

function session(overrides: Partial<Schema["CheckoutSession"]> = {}): Schema["CheckoutSession"] {
  return {
    session_token: "tok-1",
    customer_email: "buyer@demo.avnnexora.invalid",
    address_json: {},
    pin_code: "560001",
    coupon_code: "",
    subtotal_inr: "1000.00",
    discount_inr: "100.00",
    cgst_inr: "81.00",
    sgst_inr: "81.00",
    igst_inr: "0.00",
    tax_inr: "162.00",
    shipping_inr: "50.00",
    total_inr: "1112.00",
    estimated_days: 3,
    status: "open",
    confirmed_order_id: null,
    ...overrides,
  };
}

const guestBadges = { path: "/cart/badges/", body: { authenticated: false, cart_count: 1, wishlist_count: 0 } };

function fillAndCalculate() {
  const set = (label: RegExp, value: string) =>
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  set(/^Email/, "buyer@demo.avnnexora.invalid");
  set(/Recipient Name/, "Asha");
  set(/^Phone/, "9876543210");
  set(/^Address$/, "12 MG Road");
  set(/^City/, "Bengaluru");
  set(/^PIN Code/, "560001");
  fireEvent.click(screen.getByRole("button", { name: /Calculate total/ }));
}

function summary() {
  return screen.getByText("Order Summary").closest("div[class]")!.parentElement as HTMLElement;
}

afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); push.mockReset(); });

describe("after payment", () => {
  const paid = (authenticated: boolean) => [
    { path: "/cart/badges/", body: { authenticated, cart_count: 1, wishlist_count: 0 } },
    { method: "POST", path: "/checkout/sessions/", status: 201, body: session() },
    {
      method: "POST", path: "/checkout/sessions/tok-1/confirm/",
      body: {
        order: { order_number: "AVN-1001", total_inr: "1112.00", status: "pending", lookup_token: authenticated ? "" : "lk-9" },
        payment: { provider_order_id: "order_fake_1", amount_paise: 111200, currency: "INR", checkout_key: "fake_e2e" },
      },
    },
    { method: "POST", path: "/payments/e2e/simulate/", body: { provider_order_id: "order_fake_1", provider_payment_id: "pay_1", signature: "s" } },
    { method: "POST", path: "/payments/verify/", body: { status: "captured" } },
  ];

  async function payNow() {
    fillAndCalculate();
    fireEvent.click(await screen.findByRole("button", { name: /Confirm Order/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Simulate successful payment" }));
    expect(await screen.findByText("Payment confirmed.")).toBeInTheDocument();
  }

  it("takes a signed-in customer to the order's page", async () => {
    mockApi(paid(true));
    render(<CheckoutPage />);
    await payNow();
    expect(screen.getByRole("link", { name: "View your order" })).toHaveAttribute("href", "/orders/AVN-1001");
    await vi.waitFor(() => expect(push).toHaveBeenCalledWith("/orders/AVN-1001"), { timeout: 3000 });
  });

  it("keeps a guest on the page with the tracking code", async () => {
    mockApi(paid(false));
    render(<CheckoutPage />);
    await payNow();
    expect(screen.getByText("lk-9")).toBeInTheDocument();
    const signUp = screen.getByRole("link", { name: "Create an account" });
    expect(signUp).toHaveAttribute("href", "/register");
    signUp.addEventListener("click", (event) => event.preventDefault()); // jsdom cannot navigate
    fireEvent.click(signUp);
    expect(sessionStorage.getItem("avn.signupEmail")).toBe("buyer@demo.avnnexora.invalid");
    sessionStorage.clear();
    await new Promise((done) => setTimeout(done, 1700));
    expect(push).not.toHaveBeenCalled();
  });
});

describe("checkout totals and GST split", () => {
  it("shows CGST and SGST for an intra-state delivery and the backend total", async () => {
    const calls = mockApi([guestBadges, { method: "POST", path: "/checkout/sessions/", status: 201, body: session() }]);
    render(<CheckoutPage />);
    fillAndCalculate();
    expect(await screen.findByText("₹1,112")).toBeInTheDocument();
    const box = summary();
    expect(within(box).getByText("CGST")).toBeInTheDocument();
    expect(within(box).getByText("SGST")).toBeInTheDocument();
    expect(within(box).queryByText("IGST")).not.toBeInTheDocument();
    expect(within(box).getAllByText("₹81")).toHaveLength(2);
    expect(within(box).getByText("-₹100")).toBeInTheDocument();
    expect(within(box).getByText(/Shipping \(est\. 3 days\)/)).toBeInTheDocument();
    const post = calls.find((c) => c.method === "POST" && c.path === "/checkout/sessions/");
    expect(post?.body).toMatchObject({ address: { pin_code: "560001", state: "Karnataka" } });
  });

  it("shows no tax rows when the seller charges no GST", async () => {
    mockApi([
      guestBadges,
      {
        method: "POST", path: "/checkout/sessions/",
        body: session({ cgst_inr: "0.00", sgst_inr: "0.00", igst_inr: "0.00", tax_inr: "0.00", total_inr: "950.00" }),
      },
    ]);
    const { container } = render(<CheckoutPage />);
    fillAndCalculate();
    expect(await screen.findByText("₹950")).toBeInTheDocument();
    expect(container).not.toHaveTextContent(/GST/);
  });

  it("shows only IGST for an inter-state delivery", async () => {
    mockApi([
      guestBadges,
      {
        method: "POST", path: "/checkout/sessions/", status: 201,
        body: session({ cgst_inr: "0.00", sgst_inr: "0.00", igst_inr: "162.00" }),
      },
    ]);
    render(<CheckoutPage />);
    fillAndCalculate();
    const igst = await screen.findByText("IGST");
    expect(igst.nextSibling).toHaveTextContent("₹162");
    expect(screen.queryByText("CGST")).not.toBeInTheDocument();
  });

  it.each([
    [400, { address: ["PIN code is not serviceable."] }, "PIN code is not serviceable."],
    [422, { detail: "Cart is empty." }, "Cart is empty."],
    [500, null, "Request failed (500)"],
  ])("shows the backend error for a %i response", async (status, body, message) => {
    mockApi([guestBadges, { method: "POST", path: "/checkout/sessions/", status, body }]);
    render(<CheckoutPage />);
    fillAndCalculate();
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(screen.getByText(/Enter your delivery address and PIN code/)).toBeInTheDocument();
  });

  it("shows a fallback message when the network fails", async () => {
    mockApi([guestBadges, { method: "POST", path: "/checkout/sessions/", networkError: true }]);
    render(<CheckoutPage />);
    fillAndCalculate();
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not reach the server. Check your connection and try again.");
    expect(screen.getByRole("button", { name: /Calculate total/ })).toBeEnabled();
  });

  it("asks the shopper to accept changed prices, then confirms with acknowledgement", async () => {
    const updated = session({ total_inr: "1200.00" });
    const calls = mockApi([
      guestBadges,
      { method: "POST", path: "/checkout/sessions/", status: 201, body: session() },
      {
        method: "POST", path: "/checkout/sessions/tok-1/confirm/", status: 409,
        body: { changes: ["PLA Black price changed from ₹500 to ₹544"], session: updated },
      },
    ]);
    render(<CheckoutPage />);
    fillAndCalculate();
    fireEvent.click(await screen.findByRole("button", { name: /Confirm Order/ }));
    expect(await screen.findByText(/PLA Black price changed/)).toBeInTheDocument();
    expect(screen.getByText("₹1,200")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Accept Updated Totals/ }));
    await vi.waitFor(() => {
      const confirms = calls.filter((c) => c.path === "/checkout/sessions/tok-1/confirm/");
      expect(confirms.at(-1)?.body).toEqual({ acknowledge_changes: true });
    });
  });

  it("shows the order number and tracking link after confirmation", async () => {
    mockApi([
      guestBadges,
      { method: "POST", path: "/checkout/sessions/", status: 201, body: session() },
      {
        method: "POST", path: "/checkout/sessions/tok-1/confirm/",
        body: {
          order: { order_number: "AVN-1001", total_inr: "1112.00", status: "pending", lookup_token: "lk-9" },
          payment: { provider_order_id: "order_fake_1", amount_paise: 111200, currency: "INR" },
        },
      },
    ]);
    render(<CheckoutPage />);
    fillAndCalculate();
    fireEvent.click(await screen.findByRole("button", { name: /Confirm Order/ }));
    expect(await screen.findByText("AVN-1001")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Track this order" })).toHaveAttribute(
      "href", "/tracking?order=AVN-1001"
    );
    // No checkout key from the backend: the page must say so instead of showing a dead Pay button.
    expect(screen.getByText(/Online payment is unavailable/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Pay securely/ })).not.toBeInTheDocument();
  });
});
