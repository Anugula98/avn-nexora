import React from "react";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { GoodsReceiptManagement } from "@/components/inventory/GoodsReceiptManagement";
import { SupplierManagement } from "@/components/inventory/SupplierManagement";
import type { Schema } from "@/services/contract/agreement";

// Fixtures are typed as the backend's OpenAPI response components, so they always have
// the shape the API really sends (frontend/openapi/schema.yml).
function stubJson(body: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status: 200 }))
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("inventory screens render the fields the backend actually sends", () => {
  it("shows the goods receipt date from received_date", async () => {
    const grn: Schema["GoodsReceipt"] = {
      id: 1,
      receipt_number: "GRN-0001",
      supplier_invoice_number: "INV-9",
      received_date: "2026-12-01",
      quality_status: "accepted",
      status: "accepted",
      purchase_order: 4,
      warehouse: 2,
      received_by: null,
    };
    stubJson([grn]);
    render(<GoodsReceiptManagement />);
    expect(await screen.findByText("GRN-0001")).toBeInTheDocument();
    expect(screen.queryByText("Invalid Date")).not.toBeInTheDocument();
    expect(screen.getByText(new Date("2026-12-01").toLocaleDateString())).toBeInTheDocument();
  });

  it("shows supplier code and lead time", async () => {
    const supplier: Schema["Supplier"] = {
      id: 7,
      code: "SUP-PLA",
      name: "Polymer Works",
      email: "",
      phone: "",
      gstin: "29ABCDE1234F1Z5",
      contact_person: "R. Rao",
      lead_time_days: 6,
      is_active: true,
    };
    stubJson([supplier]);
    render(<SupplierManagement />);
    expect(await screen.findByText("Polymer Works")).toBeInTheDocument();
    expect(screen.getByText("SUP-PLA")).toBeInTheDocument();
    expect(screen.getByText("6 days")).toBeInTheDocument();
    expect(screen.queryByText(/undefined/)).not.toBeInTheDocument();
  });
});
