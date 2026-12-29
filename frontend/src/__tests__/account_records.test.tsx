import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import InvoicesPage from "@/app/account/invoices/page";
import OrdersPage from "@/app/orders/page";
import { OrderDetails } from "@/components/orders/OrderDetails";
import { renderToString } from "react-dom/server";
import { TrackingForm } from "@/app/tracking/TrackingForm";
import type { CustomerInvoice, CustomerOrder, TrackingResult } from "@/services/responses";
import { mockApi } from "@/test/mockApi";

// The order page opens the cart after "Order again".
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }), usePathname: () => "/orders" }));

const seller = {
  legal_name: "DEMO Legal Pvt Ltd", trade_name: "DEMO Shop", gstin: "29ABCDE1234F1Z5",
  state_name: "Karnataka", address: "1 DEMO Road, Bengaluru",
};
const order: CustomerOrder = {
  id: 1, order_number: "AVN-1", status: "shipped", discount_inr: "0.00", tax_inr: "0.00", shipping_inr: "0.00",
  total_inr: "805.82", created_at: "2026-12-14T10:00:00Z", lines: [], seller, shipping_address: null, status_history: [],
};
const invoice: CustomerInvoice = {
  id: 7, order_number: "AVN-1", invoice_number: "AVN-INV/2026-27/000001", issued_at: "2026-12-14T10:00:00Z",
  total_inr: "805.82", seller,
};

afterEach(() => vi.unstubAllGlobals());

describe.each([
  { name: "orders", Page: OrdersPage, path: "/orders/", loading: /Loading/, empty: "No orders found." },
  {
    name: "invoices", Page: InvoicesPage, path: "/invoices/", loading: /Loading/,
    empty: "Your invoices will appear here after payment.",
  },
])("$name page", ({ Page, path, loading, empty }) => {
  it("says it is loading", () => {
    mockApi([{ path, hang: true }]);
    render(<Page />);
    expect(screen.getByText(loading)).toBeInTheDocument();
  });

  it("says when there is nothing yet", async () => {
    mockApi([{ path, body: [] }]);
    render(<Page />);
    expect(await screen.findByText(empty)).toBeInTheDocument();
  });

  it.each([
    [401, () => screen.findByRole("link", { name: "Sign in" })],
    [500, () => screen.findByRole("alert")],
  ])("reports a %s without claiming there are no records", async (status, message) => {
    mockApi([{ path, status, body: { detail: "Request refused." } }]);
    render(<Page />);
    expect(await message()).toBeInTheDocument();
    expect(screen.queryByText(empty)).not.toBeInTheDocument();
  });
});

describe("seller details", () => {
  it("names the seller and GSTIN on an order", async () => {
    mockApi([{ path: "/orders/AVN-1/", body: order }]);
    render(<OrderDetails number="AVN-1" />);
    expect(await screen.findByText(/Sold by DEMO Shop/)).toHaveTextContent("GSTIN 29ABCDE1234F1Z5");
  });

  it("adds the seller's address, date and total on an invoice", async () => {
    mockApi([{ path: "/invoices/", body: [invoice] }]);
    render(<InvoicesPage />);
    expect(await screen.findByText(invoice.invoice_number)).toBeInTheDocument();
    expect(screen.getByText(/Sold by DEMO Shop/)).toHaveTextContent("1 DEMO Road, Bengaluru");
    const card = screen.getByRole("group", { name: `Invoice ${invoice.invoice_number}` });
    expect(card).toHaveTextContent("14 Dec 2026");
    expect(card).toHaveTextContent("₹805.82");
    expect(screen.getByRole("link", { name: "AVN-1" })).toHaveAttribute("href", "/orders/AVN-1");
  });

  it("leaves out what an unregistered seller does not have", async () => {
    mockApi([{ path: "/orders/AVN-1/", body: { ...order, seller: { ...seller, trade_name: "", gstin: "" } } }]);
    render(<OrderDetails number="AVN-1" />);
    expect((await screen.findByText(/Sold by/)).textContent).toBe("Sold by AVN Nexora (DEMO Legal Pvt Ltd)");
  });

  it("shows only the company name when the API sends no legal name", async () => {
    mockApi([{ path: "/orders/AVN-1/", body: { ...order, seller: { ...seller, legal_name: "", gstin: "" } } }]);
    render(<OrderDetails number="AVN-1" />);
    expect((await screen.findByText(/Sold by/)).textContent).toBe("Sold by DEMO Shop");
  });
});

it("reports an invoice that cannot be downloaded", async () => {
  mockApi([
    { path: "/invoices/", body: [invoice] },
    { path: "/invoices/7/download-link/", status: 503, body: { detail: "Invoice storage is temporarily unavailable." } },
  ]);
  render(<InvoicesPage />);
  fireEvent.click(await screen.findByRole("button", { name: "Download invoice" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("temporarily unavailable");
});

it("shows a shipment that has no tracking number yet", async () => {
  const result: TrackingResult = {
    order_number: "AVN-1", order_status: "processing",
    shipment: { awb_number: null, courier: "DEMO Courier", status: "pending", events: [] },
  };
  mockApi([{ method: "POST", path: "/orders/AVN-1/tracking/", body: result }]);
  render(<TrackingForm initialOrder="AVN-1" />);
  fireEvent.click(screen.getByRole("button", { name: "Track order" }));
  expect(await screen.findByText("Pending")).toBeInTheDocument();
  expect(screen.queryByText(/DEMO Courier/)).not.toBeInTheDocument();
});

describe("returns on a delivered order", () => {
  const custom = { id: 1, variant_id: null, name: "Custom print", variant_title: "PLA", quantity: 1 };
  const filament = { id: 2, variant_id: 5, name: "Filament", variant_title: "1 kg", quantity: 1 };

  it("offers only the items the returns API accepts", async () => {
    mockApi([{ path: "/orders/AVN-1/", body: { ...order, status: "delivered", lines: [custom, filament] } }]);
    render(<OrderDetails number="AVN-1" />);
    expect(await screen.findByLabelText(/Filament/)).toBeInTheDocument();
    expect(screen.queryByLabelText(/Custom print/)).not.toBeInTheDocument();
  });

  it("points to support when the order holds only custom prints", async () => {
    mockApi([{ path: "/orders/AVN-1/", body: { ...order, status: "delivered", lines: [custom] } }]);
    render(<OrderDetails number="AVN-1" />);
    expect(await screen.findByRole("link", { name: "Contact support" })).toHaveAttribute("href", "/support");
    expect(screen.queryByText("Request a return")).not.toBeInTheDocument();
  });
});

it("keeps Track order off until the page is ready, so the email stays out of the address", () => {
  const page = document.createElement("div");
  page.innerHTML = renderToString(<TrackingForm initialOrder="AVN-1" />);
  expect(page.querySelector('button[type="submit"]')).toBeDisabled();
});
