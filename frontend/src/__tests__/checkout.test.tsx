import React from "react";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import CheckoutPage from "@/app/checkout/page";
import type { Schema } from "@/services/contract/agreement";
import { mockApi } from "@/test/mockApi";

// One object, as in Next.js: a new one per render would run the page's effects again.
const router = vi.hoisted(() => ({ push: () => undefined, replace: () => undefined }));
vi.mock("next/navigation", () => ({ useRouter: () => router, usePathname: () => "/checkout" }));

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
    expected_delivery_date: "2027-01-08",
    status: "open",
    confirmed_order_id: null,
    ...overrides,
  };
}

const guestBadges = { path: "/cart/badges/", body: { authenticated: false, cart_count: 1, wishlist_count: 0 } };
const cart = {
  path: "/cart/",
  body: {
    cart_id: 1, subtotal_inr: "1000.00", warnings: [], items: [{
      line_id: 1, variant_id: 7, sku: "DEMO-1", title: "Jet Black", product_name: "DEMO Mobile Stand", product_slug: "demo-stand", quantity: 2,
      unit_price_inr: "500.00", gst_rate: "0.00", line_total_inr: "1000.00", stock_status: "in_stock", product_type: "printed_product",
    }],
  },
};
const calculated = { method: "POST", path: "/checkout/sessions/", status: 201, body: session() };

/** The order as the shop answers it. Without `key` there is no payment window. */
const confirmed = (key?: string) => ({
  method: "POST", path: "/checkout/sessions/tok-1/confirm/",
  body: {
    order: {
      id: 1, order_number: "AVN-1001", status: "pending_payment", lookup_token: "lk-9", customer_email: "buyer@demo.avnnexora.invalid",
      subtotal_inr: "1000.00", discount_inr: "100.00", tax_inr: "0.00", shipping_inr: "50.00", total_inr: "950.00",
      expected_delivery_date: "2027-01-08", created_at: "2026-12-30T10:00:00Z", seller: { legal_name: "" }, status_history: [],
      lines: [{
        id: 1, variant_id: 7, name: "DEMO Mobile Stand", variant_title: "Jet Black", quantity: 2, line_total_inr: "1000.00",
        product_slug: "demo-stand", product_type: "printed_product", image_url: "",
      }],
      shipping_address: { recipient_name: "Asha Rao", phone: "9876543210", line1: "12 MG Road", city: "Bengaluru", state: "Karnataka", pin_code: "560001" },
    },
    payment: { provider_order_id: "order_fake_1", amount_paise: 95000, currency: "INR", ...(key && { checkout_key: key }) },
  },
});

function fillAndContinue() {
  const set = (label: RegExp, value: string) =>
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  set(/^Email/, "buyer@demo.avnnexora.invalid");
  set(/^Full name/, "Asha Rao");
  set(/^Mobile number/, "9876543210");
  set(/^Flat, house number/, "12 MG Road");
  set(/^City/, "Bengaluru");
  set(/^PIN code/, "560001");
  fireEvent.click(screen.getByRole("button", { name: "Continue to review" }));
}

const summary = () => within(screen.getByRole("complementary", { name: "Your order" }));
const placeOrder = async () => {
  const pay = await screen.findByRole("button", { name: "Place order and pay" });
  fireEvent.click(screen.getByRole("checkbox", { name: /I am 18 or older/ }));
  fireEvent.click(pay);
};

afterEach(() => { vi.unstubAllGlobals(); delete (window as { Razorpay?: unknown }).Razorpay; });

describe("the steps", () => {
  it("places no order before the customer accepts the terms", async () => {
    const calls = mockApi([guestBadges, cart, calculated]);
    render(<CheckoutPage />);
    fillAndContinue();
    fireEvent.click(await screen.findByRole("button", { name: "Place order and pay" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Tick the box to place the order.");
    expect(calls.some((call) => call.path.endsWith("/confirm/"))).toBe(false);
  });

  it("shows the products from the start, and the delivery date before the order is placed", async () => {
    mockApi([guestBadges, cart, calculated]);
    render(<CheckoutPage />);
    expect(await summary().findByText("DEMO Mobile Stand")).toBeInTheDocument();
    expect(summary().getByText("Jet Black, quantity 2")).toBeInTheDocument();
    expect(summary().getByText("After your PIN code")).toBeInTheDocument();
    fillAndContinue();
    const heading = await screen.findByRole("heading", { name: "Check your order" });
    await vi.waitFor(() => expect(heading).toHaveFocus());
    expect(screen.getByRole("heading", { name: /Friday,? 8 January/ })).toBeInTheDocument();
    expect(screen.getByText(/12 MG Road, Bengaluru, Karnataka 560001/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Change delivery address" }));
    expect(screen.getByLabelText(/^Flat, house number/)).toHaveValue("12 MG Road");
  });

  it("applies a coupon on the review step and says why another one does not work", async () => {
    const calls = mockApi([guestBadges, cart, calculated]);
    render(<CheckoutPage />);
    fillAndContinue();
    const box = await screen.findByLabelText("Coupon code");
    await screen.findByRole("heading", { name: "Check your order" });
    vi.unstubAllGlobals();
    mockApi([guestBadges, cart, { method: "POST", path: "/checkout/sessions/", status: 400, body: { detail: "Coupon code not found." } }]);
    fireEvent.change(screen.getByLabelText("Coupon code"), { target: { value: "WRONG" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply" }));
    expect(await screen.findByText("Coupon code not found.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Place order and pay" })).toBeEnabled();

    vi.unstubAllGlobals();
    const good = mockApi([{ ...calculated, body: session({ coupon_code: "SAVE10" }) }]);
    fireEvent.change(screen.getByLabelText("Coupon code"), { target: { value: "save10" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply" }));
    expect(await screen.findByText("SAVE10")).toBeInTheDocument();
    expect(good.at(-1)?.body).toMatchObject({ coupon_code: "save10" });
    expect(calls.length).toBeGreaterThan(0);
    expect(box).not.toBeInTheDocument();
  });
});

describe("payment", () => {
  const simulated = [
    { method: "POST", path: "/payments/e2e/simulate/", body: { provider_order_id: "order_fake_1", provider_payment_id: "pay_1", signature: "s" } },
    { method: "POST", path: "/payments/verify/", body: { status: "captured" } },
  ];
  async function payNow() {
    fillAndContinue();
    await placeOrder();
    fireEvent.click(await screen.findByRole("button", { name: "Simulate successful payment" }));
    expect(await screen.findByRole("heading", { name: "Thank you, Asha. Your order is paid." })).toBeInTheDocument();
  }

  it("shows a signed-in customer the way to the order, and no code", async () => {
    mockApi([{ ...guestBadges, body: { ...guestBadges.body, authenticated: true } }, cart, calculated, confirmed("fake_e2e"), ...simulated]);
    render(<CheckoutPage />);
    await payNow();
    expect(screen.getByRole("link", { name: "View your order" })).toHaveAttribute("href", "/orders/AVN-1001");
    expect(screen.queryByText("lk-9")).not.toBeInTheDocument();
    // The same stages as on the order page.
    const progress = within(screen.getByRole("list", { name: "Order progress" }));
    expect(progress.getAllByRole("listitem").map((step) => step.querySelector("p")!.textContent))
      .toEqual(["Order placed", "Payment confirmed", "Packed & Processed", "Shipped", "Delivered"]);
    expect(progress.getByText("Payment confirmed").closest("li")).toHaveAttribute("aria-current", "step");
    expect(progress.getByText(/^Expected: /)).toBeInTheDocument();
  });

  it("shows a guest the tracking code and offers an account", async () => {
    mockApi([guestBadges, cart, calculated, confirmed("fake_e2e"), ...simulated]);
    render(<CheckoutPage />);
    await payNow();
    expect(screen.getByText("lk-9")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Track this order" })).toHaveAttribute("href", "/tracking?order=AVN-1001");
    const signUp = screen.getByRole("link", { name: "Create an account" });
    expect(signUp).toHaveAttribute("href", "/register");
    signUp.addEventListener("click", (event) => event.preventDefault()); // jsdom cannot navigate
    fireEvent.click(signUp);
    expect(sessionStorage.getItem("avn.signupEmail")).toBe("buyer@demo.avnnexora.invalid");
    sessionStorage.clear();
  });

  /** Stands in for Razorpay's window: the test decides what the customer does in it. */
  function fakeRazorpay() {
    const seen: { options?: Record<string, never> & { handler: (proof: object) => void; modal: { ondismiss: () => void }; prefill: object }; fail?: () => void } = {};
    (window as { Razorpay?: unknown }).Razorpay = class {
      constructor(options: never) { seen.options = options; }
      on(_: string, listener: () => void) { seen.fail = listener; }
      open() {}
    };
    return seen;
  }

  it("opens the window on the chosen way to pay, and offers another try after a failure", async () => {
    const razorpay = fakeRazorpay();
    mockApi([guestBadges, cart, calculated, confirmed("rzp_test_demo")]);
    render(<CheckoutPage />);
    fillAndContinue();
    await placeOrder();
    expect(await screen.findByRole("heading", { name: "Pay ₹950" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("radio", { name: /^Net banking/ }));
    fireEvent.click(screen.getByRole("button", { name: "Pay by net banking" }));
    await vi.waitFor(() => expect(razorpay.options?.prefill).toEqual({
      name: "Asha Rao", email: "buyer@demo.avnnexora.invalid", contact: "9876543210", method: "netbanking",
    }));
    act(() => { razorpay.fail!(); razorpay.options!.modal.ondismiss(); });
    expect(screen.getByRole("alert")).toHaveTextContent("The payment did not go through");
    expect(screen.getByRole("button", { name: "Try again with net banking" })).toBeEnabled();
  });

  it("asks not to pay twice while the bank has not confirmed, and gives a guest the code", async () => {
    const razorpay = fakeRazorpay();
    mockApi([guestBadges, cart, calculated, confirmed("rzp_test_demo"), { method: "POST", path: "/payments/verify/", body: { status: "created" } }]);
    render(<CheckoutPage />);
    fillAndContinue();
    await placeOrder();
    fireEvent.click(await screen.findByRole("button", { name: "Pay by UPI" }));
    await vi.waitFor(() => expect(razorpay.options).toBeDefined());
    act(() => razorpay.options!.handler({ razorpay_order_id: "order_fake_1", razorpay_payment_id: "pay_1", razorpay_signature: "s" }));
    expect(await screen.findByRole("heading", { name: "Checking your payment" })).toBeInTheDocument();
    expect(screen.getByText("Please do not pay again.", { exact: false })).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Check payment status" })).toBeInTheDocument();
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();
    expect(screen.getByText("lk-9")).toBeInTheDocument();
  });
});

describe("checkout totals and GST split", () => {
  it("shows CGST and SGST for an intra-state delivery and the backend total", async () => {
    const calls = mockApi([guestBadges, { method: "POST", path: "/checkout/sessions/", status: 201, body: session() }]);
    render(<CheckoutPage />);
    fillAndContinue();
    const box = summary();
    expect(await box.findByText("₹1,112")).toBeInTheDocument();
    expect(box.getByText("CGST")).toBeInTheDocument();
    expect(box.getByText("SGST")).toBeInTheDocument();
    expect(box.queryByText("IGST")).not.toBeInTheDocument();
    expect(box.getAllByText("₹81")).toHaveLength(2);
    expect(box.getByText("-₹100")).toBeInTheDocument();
    expect(box.getByText("Delivery before GST").nextSibling).toHaveTextContent("₹50");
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
    fillAndContinue();
    expect(await summary().findByText("₹950")).toBeInTheDocument();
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
    fillAndContinue();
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
    fillAndContinue();
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(screen.getByRole("heading", { name: "Where should we send it?" })).toBeInTheDocument();
  });

  it("shows a fallback message when the network fails", async () => {
    mockApi([guestBadges, { method: "POST", path: "/checkout/sessions/", networkError: true }]);
    render(<CheckoutPage />);
    fillAndContinue();
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not reach the server. Check your connection and try again.");
    expect(screen.getByRole("button", { name: "Continue to review" })).toBeEnabled();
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
    fillAndContinue();
    await placeOrder();
    expect(await screen.findByText(/PLA Black price changed/)).toBeInTheDocument();
    expect(summary().getByText("₹1,200")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Accept new total and pay" }));
    await vi.waitFor(() => {
      const confirms = calls.filter((c) => c.path === "/checkout/sessions/tok-1/confirm/");
      expect(confirms.at(-1)?.body).toEqual({ acknowledge_changes: true });
    });
  });

  it("says so when there is no payment window, and gives a guest the code", async () => {
    mockApi([guestBadges, cart, calculated, confirmed()]);
    render(<CheckoutPage />);
    fillAndContinue();
    await placeOrder();
    expect(await screen.findByText("AVN-1001")).toBeInTheDocument();
    expect(screen.getByText("lk-9")).toBeInTheDocument();
    // No checkout key from the backend: the page must say so instead of showing a dead Pay button.
    expect(screen.getByText(/Online payment is unavailable/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Pay/ })).not.toBeInTheDocument();
  });
});
