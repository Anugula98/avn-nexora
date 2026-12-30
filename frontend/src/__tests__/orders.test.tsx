import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import OrdersPage from "@/app/orders/page";
import { OrderDetails } from "@/components/orders/OrderDetails";
import { orderSteps } from "@/lib/accountRecords";
import type { CustomerOrder, CustomerOrderDetail, CustomerOrderLine } from "@/services/responses";
import { mockApi } from "@/test/mockApi";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }), usePathname: () => "/orders" }));

const line = (id: number, changes: Partial<CustomerOrderLine> = {}): CustomerOrderLine => ({
  id, variant_id: id, name: `DEMO spool ${id}`, variant_title: "Black", quantity: 1, line_total_inr: "599.00", gst_rate: "0.00",
  product_slug: `spool-${id}`, product_type: "filament", image_url: "", ...changes,
});
const order = (changes: Partial<CustomerOrderDetail> = {}): CustomerOrderDetail => ({
  id: 1, order_number: "AVN-1", status: "paid", discount_inr: "100.00", tax_inr: "0.00", shipping_inr: "149.00",
  total_inr: "1247.00", created_at: "2026-12-14T10:00:00Z", seller: { legal_name: "DEMO Shop" },
  lines: [line(1), line(2, { quantity: 2 })],
  shipping_address: { recipient_name: "DEMO Buyer", phone: "9876543210", line1: "1 DEMO Road", city: "Bengaluru", state: "Karnataka", pin_code: "560001" },
  status_history: [{ to_status: "paid", created_at: "2026-12-14T10:05:00Z" }],
  refunds: [],
  can_pay_online: false,
  can_change_address: false,
  customer_email: "buyer@demo.invalid",
  lookup_token: "TOKEN-1",
  ...changes,
});
const tracking = (shipment: object | null = null) => ({ path: "/orders/AVN-1/tracking/", body: { order_number: "AVN-1", order_status: "paid", shipment } });

afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); push.mockReset(); });

describe("list of orders", () => {
  it("shows each order with its first item, and filters by status", async () => {
    mockApi([{ path: "/orders/", body: [order(), order({ id: 2, order_number: "AVN-2", status: "delivered", lines: [line(3)] })] }]);
    render(<OrdersPage />);
    const card = within(await screen.findByRole("group", { name: "Order AVN-1" }));
    expect(card.getByRole("link", { name: "AVN-1" })).toHaveAttribute("href", "/orders/AVN-1");
    expect(card.getByText("DEMO spool 1")).toHaveTextContent("and 1 more");
    expect(card.getByText("₹1,247")).toBeInTheDocument();
    expect(screen.getByText(/updates by itself/)).toBeInTheDocument();

    expect(screen.queryByRole("button", { name: /^Cancelled/ })).not.toBeInTheDocument(); // no such order
    fireEvent.click(screen.getByRole("button", { name: "Delivered (1)" }));
    expect(screen.queryByRole("group", { name: "Order AVN-1" })).not.toBeInTheDocument();
    expect(screen.getByRole("group", { name: "Order AVN-2" })).toBeInTheDocument();
  });
});

describe("order steps", () => {
  const words = (value: CustomerOrder) => orderSteps(value).map((step) => `${step.label}: ${step.state}`);
  const history = (...names: string[]) => names.map((to_status) => ({ to_status, created_at: "2026-12-15T10:00:00Z" }));

  it("shows what is still to come while the order is on its way", () => {
    const expected = ["Order placed: done", "Payment confirmed: done", "Shipped: next", "Delivered: next"];
    expect(words(order())).toEqual(expected);
    expect(words(order({ status: "processing", status_history: history("paid", "processing") }))).toEqual(expected);
  });
  it("ends at a cancellation, also before payment", () => {
    expect(words(order({ status: "cancelled", status_history: history("cancelled") }))).toEqual(["Order placed: done", "Cancelled: stopped"]);
    expect(words(order({ status: "cancelled", status_history: history("paid", "cancelled") })))
      .toEqual(["Order placed: done", "Payment confirmed: done", "Cancelled: stopped"]);
  });
  it("continues after the delivery of a returned order", () => {
    expect(words(order({ status: "returned", status_history: history("paid", "processing", "shipped", "delivered", "return_requested", "returned") })))
      .toEqual(["Order placed: done", "Payment confirmed: done", "Shipped: done", "Delivered: done", "Return requested: done", "Returned: done"]);
  });
});

describe("one order", () => {
  const home = { recipient_name: "DEMO Buyer", phone: "9000000000", line1: "1 DEMO Road", city: "Pune", state: "Maharashtra", pin_code: "411018" };
  it("lets the customer pay an order that is still unpaid, and only then", async () => {
    const calls = mockApi([
      { path: "/orders/AVN-1/", body: order({ status: "pending_payment", status_history: [], can_pay_online: true }) }, tracking(),
      { method: "POST", path: "/payments/orders/AVN-1/initiate/", body: { provider_order_id: "order_1", amount_paise: 124700, currency: "INR", status: "created", checkout_key: "fake_e2e" } },
    ]);
    const { unmount } = render(<OrderDetails number="AVN-1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Pay now, ₹1,247" }));
    expect(await screen.findByRole("button", { name: "Simulate successful payment" })).toBeInTheDocument();
    expect(calls.find((call) => call.path === "/payments/orders/AVN-1/initiate/")?.body).toEqual({ token: "TOKEN-1" });
    unmount();

    mockApi([{ path: "/orders/AVN-1/", body: order() }, tracking()]);
    render(<OrderDetails number="AVN-1" />);
    await screen.findByRole("heading", { level: 1, name: "Order AVN-1" });
    expect(screen.queryByRole("button", { name: /Pay now/ })).not.toBeInTheDocument();
  });

  it("changes the delivery address until the order is packed", async () => {
    const calls = mockApi([
      { path: "/orders/AVN-1/", body: order({ can_change_address: true, shipping_address: home }) }, tracking(),
      { method: "PUT", path: "/orders/AVN-1/address/", body: order({ can_change_address: true, shipping_address: { ...home, line1: "2 NEW Road" } }) },
    ]);
    render(<OrderDetails number="AVN-1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Change address" }));
    const dialog = within(screen.getByRole("dialog", { name: "Change the delivery address" }));
    expect(dialog.getByLabelText("Address")).toHaveValue("1 DEMO Road");
    fireEvent.change(dialog.getByLabelText("Address"), { target: { value: "2 NEW Road" } });
    fireEvent.click(dialog.getByRole("button", { name: "Save address" }));
    expect(await screen.findByText("The delivery address is changed.")).toBeInTheDocument();
    expect(calls.find((call) => call.method === "PUT")?.body).toEqual({ ...home, line2: "", line1: "2 NEW Road" });
    expect(screen.getByText("2 NEW Road")).toBeInTheDocument();
  });

  it("offers no new address for a packed order", async () => {
    mockApi([{ path: "/orders/AVN-1/", body: order({ status: "processing", shipping_address: home }) }, tracking()]);
    render(<OrderDetails number="AVN-1" />);
    await screen.findByText("1 DEMO Road");
    expect(screen.queryByRole("button", { name: "Change address" })).not.toBeInTheDocument();
  });

  it("puts the items back in the cart with Order again", async () => {
    const calls = mockApi([
      { path: "/orders/AVN-1/", body: order() }, tracking(),
      { method: "POST", path: "/cart/items/", body: { cart_id: 1, items: [], subtotal_inr: "0.00", warnings: [] } },
    ]);
    render(<OrderDetails number="AVN-1" />);
    fireEvent.click(await screen.findByRole("button", { name: /Order again/ }));
    await vi.waitFor(() => expect(push).toHaveBeenCalledWith("/cart"));
    expect(calls.filter((call) => call.path === "/cart/items/").map((call) => call.body)).toEqual([
      { variant_id: 1, quantity: 1, add: true }, { variant_id: 2, quantity: 2, add: true },
    ]);
  });

  it("says which items could not go back in the cart", async () => {
    mockApi([
      { path: "/orders/AVN-1/", body: order({ lines: [line(1), line(2, { variant_id: null, name: "Custom print" })] }) }, tracking(),
      { method: "POST", path: "/cart/items/", body: { cart_id: 1, items: [], subtotal_inr: "0.00", warnings: [] } },
    ]);
    render(<OrderDetails number="AVN-1" />);
    fireEvent.click(await screen.findByRole("button", { name: /Order again/ }));
    expect(await screen.findByText(/Not added: Custom print/)).toBeInTheDocument();
    expect(push).not.toHaveBeenCalled();
  });

  it("offers no Order again before payment", async () => {
    mockApi([{ path: "/orders/AVN-1/", body: order({ status: "pending_payment" }) }, tracking()]);
    render(<OrderDetails number="AVN-1" />);
    expect(await screen.findByRole("heading", { level: 1, name: "Order AVN-1" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Order again/ })).not.toBeInTheDocument();
  });

  it("shows the items, the address and how the total is made up", async () => {
    mockApi([{ path: "/orders/AVN-1/", body: order({ lines: [line(1), line(2, { quantity: 2, product_slug: "", variant_id: null })] }) }, tracking()]);
    render(<OrderDetails number="AVN-1" />);
    expect(await screen.findByRole("heading", { level: 1, name: "Order AVN-1" })).toBeInTheDocument();
    expect(screen.getByText("3 items")).toBeInTheDocument();
    expect(screen.getByText("You saved ₹100")).toBeInTheDocument();
    expect(screen.getByText("1 DEMO Road")).toBeInTheDocument();
    expect(screen.getByText("Shipping").parentElement).toHaveTextContent("₹149");
    expect(screen.queryByText("GST")).not.toBeInTheDocument(); // none was charged
    const items = within(screen.getByRole("list", { name: "Items in this order" }));
    expect(items.getByRole("link", { name: "DEMO spool 1" })).toHaveAttribute("href", "/products/spool-1");
    expect(items.queryByRole("link", { name: "DEMO spool 2" })).not.toBeInTheDocument();
  });

  it("updates the status and the courier's reports by itself", async () => {
    vi.useFakeTimers();
    const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
    mockApi([{ path: "/orders/AVN-1/", body: order() }, tracking()]);
    render(<OrderDetails number="AVN-1" />);
    await pass(0);
    expect(screen.getByText("Paid")).toBeInTheDocument();
    mockApi([{ path: "/orders/AVN-1/", body: order({ status: "shipped" }) }, tracking({
      awb_number: "DEMO123", courier: "DEMO Courier", status: "in_transit",
      events: [{ courier_status: "Picked up", location: "Bengaluru", description: "", occurred_at: "2026-12-15T10:00:00Z" }],
    })]);
    await pass(10_000);
    expect(screen.getByText(/Tracking number DEMO123/)).toBeInTheDocument();
    expect(screen.getByText("Picked up")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Cancel Order" })).not.toBeInTheDocument();
  });

  const invented = /4:00|OTP|security|Hub|On Time|On Schedule|Live on Map/i;
  const shown = async (value: CustomerOrder, shipment: object | null = null) => {
    mockApi([{ path: "/orders/AVN-1/", body: value }, tracking(shipment)]);
    const { container } = render(<OrderDetails number="AVN-1" />);
    await screen.findByRole("heading", { level: 1, name: "Order AVN-1" });
    return container;
  };

  it("promises no more than the order's own delivery date", async () => {
    const page = await shown(order({ expected_delivery_date: "2026-12-31", estimated_days: 3 }));
    expect(screen.getByText(/^Expected delivery: .*31 Dec/)).toBeInTheDocument();
    expect(page).not.toHaveTextContent(invented);
    expect(screen.getAllByText(/^Expected: 31 Dec/)).toHaveLength(1); // the delivery, not the shipping
    expect(page).not.toHaveTextContent("Delhivery"); // no courier has the parcel yet
    expect(screen.queryByRole("link", { name: /Track on/ })).not.toBeInTheDocument();
  });

  it.each(["cancelled", "return_requested", "returned", "refunded", "delivered"])("shows no delivery date for a %s order", async (status) => {
    const page = await shown(order({ status, expected_delivery_date: "2026-12-31", estimated_days: 3 }));
    expect(page).not.toHaveTextContent(/expected|delivery date|once your order ships/i);
    expect(page).not.toHaveTextContent(invented);
  });

  it("shows what was refunded and when, or that a refund has started", async () => {
    const created_at = "2026-12-28T12:46:57Z";
    await shown(order({
      status: "cancelled",
      refunds: [
        { amount_inr: "748.00", status: "processed", created_at },
        { amount_inr: "499.00", status: "pending", created_at: "2026-12-29T05:00:00Z" },
      ],
    }));
    expect(screen.getByText(/^₹748 refunded on 28 Dec 2026/)).toBeInTheDocument();
    expect(screen.getByText(/^Refund of ₹499 started on 29 Dec 2026/)).toBeInTheDocument();
  });

  it("says nothing about a refund when there is none", async () => {
    await shown(order({ status: "cancelled" }));
    expect(screen.getByRole("region", { name: "Payment details" })).not.toHaveTextContent(/refund/i);
  });

  it("shows a returned order as returned, not as just paid", async () => {
    const at = "2026-12-20T10:00:00Z";
    await shown(order({ status: "returned", status_history: ["paid", "shipped", "delivered", "returned"].map((to_status) => ({ to_status, created_at: at })) }));
    const steps = within(screen.getByRole("list", { name: "Order progress" })).getAllByRole("listitem");
    expect(steps.at(-1)).toHaveTextContent("Returned");
    expect(steps).toHaveLength(5);
  });

  it.each([
    ["Delhivery", "https://www.delhivery.com/track-v2/package/DEMO123"],
    ["DEMO Courier", null], // we do not know its address
  ])("links to the parcel at %s only when its page is known", async (courier, href) => {
    await shown(order({ status: "shipped" }), { awb_number: "DEMO123", courier, status: "in_transit", events: [] });
    const link = screen.queryByRole("link", { name: /Track on/ });
    expect(link?.getAttribute("href") ?? null).toBe(href);
  });

  it("still shows the order when the courier's updates fail", async () => {
    mockApi([{ path: "/orders/AVN-1/", body: order() }, { path: "/orders/AVN-1/tracking/", status: 503 }]);
    render(<OrderDetails number="AVN-1" />);
    expect(await screen.findByRole("heading", { name: "Order AVN-1" })).toBeInTheDocument();
  });

  it.each([
    [404, "This order was not found"],
    [500, "Your order could not be loaded"],
  ])("explains a %s", async (status, title) => {
    mockApi([{ path: "/orders/AVN-1/", status }, tracking()]);
    render(<OrderDetails number="AVN-1" />);
    expect(await screen.findByRole("heading", { name: title })).toBeInTheDocument();
  });
});

describe("cancelling an order", () => {
  it.each([
    ["paid", /₹1,247 will be refunded/],
    ["pending_payment", /^Order AVN-1 is cancelled\.$/],
  ])("asks first, then tells the customer what happens to a %s order", async (status, message) => {
    const calls = mockApi([
      { path: "/orders/AVN-1/", body: order({ status }) }, tracking(),
      { method: "POST", path: "/orders/AVN-1/cancel/", body: order({ status: "cancelled" }) },
    ]);
    render(<OrderDetails number="AVN-1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Cancel Order" }));
    expect(calls.some((call) => call.method === "POST")).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Yes, cancel it" }));
    expect(await screen.findByRole("status")).toHaveTextContent(message);
    expect(calls.filter((call) => call.method === "POST")).toHaveLength(1);
  });

  it("says why an order cannot be cancelled", async () => {
    mockApi([
      { path: "/orders/AVN-1/", body: order() }, tracking(),
      { method: "POST", path: "/orders/AVN-1/cancel/", status: 400, body: { detail: "DEMO: already shipped." } },
    ]);
    render(<OrderDetails number="AVN-1" />);
    fireEvent.click(await screen.findByRole("button", { name: "Cancel Order" }));
    fireEvent.click(screen.getByRole("button", { name: "Yes, cancel it" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("DEMO: already shipped.");
  });
});
