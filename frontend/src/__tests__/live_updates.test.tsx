import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import OrdersPage from "@/app/orders/page";
import { TrackingForm } from "@/app/tracking/TrackingForm";
import { ProductInteractive } from "@/components/catalog/ProductInteractive";
import { fetchProductBySlug, type Product } from "@/services/catalog";
import { mockApi } from "@/test/mockApi";

vi.mock("next/navigation", () => ({ usePathname: () => "/orders", useRouter: () => ({ push: vi.fn() }) }));

const variant = {
  id: 1, sku: "PLA-1", title: "Black", price_inr: "900.00", gst_rate: "18", hsn_code: "3916", colour: "", colour_hex: "",
  material: "", is_active: true, stock_status: "in_stock", low_stock_count: null,
};
const product = { id: 1, name: "PLA", slug: "pla", product_type: "printer", variants: [variant], media: [] } as unknown as Product;
const api = (changes: object) => ({ path: "/catalog/products/pla/", body: { ...product, variants: [{ ...variant, ...changes }] } });

let hidden = false;
const setHidden = (value: boolean) => act(async () => {
  hidden = value;
  document.dispatchEvent(new Event("visibilitychange"));
});
const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

beforeEach(() => {
  hidden = false;
  vi.useFakeTimers();
  vi.spyOn(document, "hidden", "get").mockImplementation(() => hidden);
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("live stock", () => {
  it("corrects a cached page at once and again after 30 seconds", async () => {
    mockApi([api({ price_inr: "850.00", low_stock_count: 2 })]);
    render(<ProductInteractive product={product} />);
    expect(screen.getByText("₹1,062")).toBeInTheDocument();
    await pass(0);
    expect(screen.getByText("₹1,003")).toBeInTheDocument();
    expect(screen.getByText(/Only 2 left/)).toBeInTheDocument();

    mockApi([api({ stock_status: "out_of_stock" })]);
    await pass(30_000);
    expect(screen.getByRole("heading", { name: "This product is out of stock" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add to cart" })).not.toBeInTheDocument();
  });

  it("keeps the last values while the API fails, and stops a withdrawn variant from being bought", async () => {
    mockApi([{ path: "/catalog/products/pla/", networkError: true }]);
    render(<ProductInteractive product={product} />);
    await pass(30_000);
    expect(screen.getByText(/^In stock\./)).toBeInTheDocument();
    mockApi([{ path: "/catalog/products/pla/", body: { ...product, variants: [] } }]);
    await pass(30_000);
    expect(screen.getByRole("heading", { name: "This product is out of stock" })).toBeInTheDocument();
  });

  it("pauses in a hidden tab, refreshes on return and stops after leaving the page", async () => {
    const calls = mockApi([api({})]);
    const { unmount } = render(<ProductInteractive product={product} />);
    await pass(0);
    await setHidden(true);
    await pass(300_000);
    expect(calls).toHaveLength(1);
    await setHidden(false);
    await pass(0);
    expect(calls).toHaveLength(2);
    unmount();
    await pass(60_000);
    expect(calls).toHaveLength(2);
  });

  it("does not poll in the quick view", async () => {
    const calls = mockApi([api({})]);
    render(<ProductInteractive product={product} preview />);
    await pass(60_000);
    expect(calls).toHaveLength(0);
  });

  it("tells a missing product from a busy API", async () => {
    mockApi([]);
    await expect(fetchProductBySlug("gone")).resolves.toBeNull();
    mockApi([{ path: "/catalog/products/pla/", status: 503 }]);
    const busy = expect(fetchProductBySlug("pla")).rejects.toThrow("503");
    await pass(1500);
    await busy;
  });
});

describe("live order status", () => {
  const order = (status: string) => ({ id: 1, order_number: "AVN-1", status, total_inr: "10.00", created_at: "", lines: [] });

  it("updates the order list until every order is finished", async () => {
    mockApi([{ path: "/orders/", body: [order("paid")] }]);
    render(<OrdersPage />);
    await pass(0);
    expect(screen.getByText("Paid")).toBeInTheDocument();
    const calls = mockApi([{ path: "/orders/", body: [order("delivered")] }]);
    await pass(10_000);
    expect(screen.getByText("Delivered")).toBeInTheDocument();
    await pass(120_000);
    expect(calls).toHaveLength(1);
  });

  it("opens a guest's order from the emailed link and clears the code from the address", async () => {
    window.history.replaceState(null, "", "/tracking?order=AVN-2#code=secret-code");
    const calls = mockApi([
      { path: "/orders/AVN-2/tracking/", method: "POST", body: { order_number: "AVN-2", order_status: "shipped", shipment: null } },
    ]);
    render(<TrackingForm initialOrder="AVN-2" />);
    await pass(0);
    expect(screen.getByText("Shipped")).toBeInTheDocument();
    expect(calls.find((call) => call.path === "/orders/AVN-2/tracking/")?.body).toEqual({ email: "", token: "secret-code" });
    expect(window.location.hash).toBe("");
    window.history.replaceState(null, "", "/");
  });

  it("asks a signed-in customer for the order number only", async () => {
    mockApi([
      { path: "/cart/badges/", body: { authenticated: true, cart_count: 0, wishlist_count: 0 } },
      { path: "/orders/AVN-1/tracking/", method: "POST", body: { order_number: "AVN-1", order_status: "paid", shipment: null } },
    ]);
    render(<TrackingForm initialOrder="AVN-1" />);
    await pass(0);
    expect(screen.queryByLabelText("Email for guest orders")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Guest tracking code")).not.toBeInTheDocument();
    expect(screen.getByText("Paid")).toBeInTheDocument();
  });

  it("turns Track order on only when the guest fields are settled, so it never moves off a click", async () => {
    let answer: (response: Response) => void = () => {};
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>((resolve) => { answer = resolve; })));
    render(<TrackingForm initialOrder="" />);
    await pass(2_900);
    expect(screen.getByRole("button", { name: "Track order" })).toBeDisabled();
    await pass(200);
    expect(screen.getByRole("button", { name: "Track order" })).toBeEnabled();
    // An answer this late no longer takes the fields away.
    answer(Response.json({ authenticated: true, cart_count: 0, wishlist_count: 0 }));
    await pass(0);
    expect(screen.getByLabelText("Email for guest orders")).toBeInTheDocument();
  });

  it("refreshes a guest's tracking result with the same details", async () => {
    const path = "/orders/AVN-1/tracking/";
    const answer = (order_status: string) => [{ path, method: "POST", body: { order_number: "AVN-1", order_status, shipment: null } }];
    mockApi(answer("processing"));
    render(<TrackingForm initialOrder="AVN-1" />);
    fireEvent.change(screen.getByLabelText("Email for guest orders"), { target: { value: "a@example.com" } });
    fireEvent.change(screen.getByLabelText("Guest tracking code"), { target: { value: "code" } });
    fireEvent.submit(screen.getByRole("button", { name: "Track order" }).closest("form")!);
    await pass(0);
    expect(screen.getByText("Processing")).toBeInTheDocument();
    const calls = mockApi(answer("shipped"));
    await pass(30_000);
    expect(screen.getByText("Shipped")).toBeInTheDocument();
    expect(calls.find((call) => call.path === path)?.body).toEqual({ email: "a@example.com", token: "code" });
  });
});
