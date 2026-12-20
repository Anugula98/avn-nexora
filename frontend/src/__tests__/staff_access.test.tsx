import React from "react";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import AdminFinancePage from "@/app/admin/finance/page";
import AdminInventoryPage from "@/app/admin/inventory/page";
import AdminLabelsPage from "@/app/admin/labels/page";
import AdminLabelTemplatesPage from "@/app/admin/labels/templates/page";
import AdminLabelPrintersPage from "@/app/admin/labels/printers/page";
import AdminManufacturingPage from "@/app/admin/manufacturing/page";
import AdminMarketingPage from "@/app/admin/marketing/page";
import AdminOrdersPage from "@/app/admin/orders/page";
import AdminProductsPage from "@/app/admin/products/page";
import AdminQuotationsPage from "@/app/admin/quotations/page";
import { mockApi } from "@/test/mockApi";

vi.mock("next/navigation", () => ({
  usePathname: () => "/admin",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const PAGES: [string, () => React.ReactElement][] = [
  ["finance", () => <AdminFinancePage />],
  ["inventory", () => <AdminInventoryPage />],
  ["labels", () => <AdminLabelsPage />],
  ["label templates", () => <AdminLabelTemplatesPage />],
  ["label printers", () => <AdminLabelPrintersPage />],
  ["manufacturing", () => <AdminManufacturingPage />],
  ["marketing", () => <AdminMarketingPage />],
  ["orders", () => <AdminOrdersPage />],
  ["products", () => <AdminProductsPage />],
  ["quotations", () => <AdminQuotationsPage />],
];

const everyGet = /.*/;

afterEach(() => vi.unstubAllGlobals());

describe("staff pages only show controls to users the backend lets in", () => {
  it.each(PAGES)("%s: a user without the role sees a refusal and no controls", async (_, page) => {
    mockApi([{ path: everyGet, status: 403, body: { detail: "You do not have permission to perform this action." } }]);
    render(page());
    expect(await screen.findByRole("alert")).toHaveTextContent(/do not have permission/i);
    expect(screen.queryAllByRole("button")).toHaveLength(0);
    expect(screen.queryAllByRole("textbox")).toHaveLength(0);
    expect(screen.queryAllByRole("table")).toHaveLength(0);
  });

  it.each(PAGES)("%s: a signed-out visitor is sent to sign in", async (_, page) => {
    mockApi([{ path: everyGet, status: 401, body: { detail: "Authentication credentials were not provided." } }]);
    render(page());
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /sign in/i }).getAttribute("href")).toMatch(/^\/login/);
    expect(screen.queryAllByRole("button")).toHaveLength(0);
  });
});

const EMPTY_ROUTES = [
  {
    path: "/admin/invoices/gst-summary/",
    body: {
      financial_year: "2026-27", net_total_inr: "0.00", net_cgst_inr: "0.00", net_sgst_inr: "0.00",
      net_igst_inr: "0.00", invoice_count: "0", credit_note_count: "0",
    },
  },
  {
    path: "/manufacturing/dashboard/",
    body: {
      printer_utilisation_percent: 0, active_printers: 0, printing_printers: 0, queue_length: 0,
      failure_rate_percent: 0, total_material_used_grams: "0", on_time_delivery_percent: 0,
    },
  },
  { path: "/admin/catalog/products/", body: { count: 0, next: null, previous: null, results: [] } },
  { path: everyGet, body: [] },
];

describe("staff pages with access and no data", () => {
  const EMPTY_TEXT: Record<string, RegExp> = {
    finance: /No unresolved mismatches/,
    inventory: /No stock levels yet/,
    labels: /No jobs yet/,
    "label templates": /No templates yet/,
    "label printers": /No printers yet/,
    manufacturing: /No print jobs in the queue/,
    marketing: /No coupons yet/,
    orders: /No orders found/,
    products: /Bulk CSV Import/,
    quotations: /No quote requests/,
  };

  it.each(PAGES)("%s: shows an empty-state message, not an error", async (name, page) => {
    mockApi(EMPTY_ROUTES);
    render(page());
    expect(await screen.findByText(EMPTY_TEXT[name])).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
