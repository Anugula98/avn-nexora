import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import QuoteDetailPage from "@/app/quotes/[id]/page";
import { statusLabel } from "@/components/ui/badge";
import type { QuoteRequestDto } from "@/services/quotations";
import { mockApi } from "@/test/mockApi";

vi.mock("next/navigation", () => ({
  useParams: () => ({ id: "q-1" }),
  usePathname: () => "/quotes/q-1",
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

function quote(overrides: Partial<QuoteRequestDto> = {}): QuoteRequestDto {
  return {
    id: "q-1",
    quote_number: "QT-2026-0007",
    customer_email: "buyer@demo.avnnexora.invalid",
    configuration_id: "c-1",
    model_file_id: "f-1",
    status: "quoted",
    pricing_version: 3,
    auto_estimate_snapshot: {},
    final_subtotal_inr: "1000.00",
    gst_rate_percent: "18.00",
    gst_amount_inr: "180.00",
    shipping_inr: "60.00",
    final_total_inr: "1240.00",
    staff_notes: "",
    customer_notes: "",
    expires_at: "2026-12-20T00:00:00Z",
    order_id: null,
    status_history: [],
    created_at: "2026-12-10T00:00:00Z",
    updated_at: "2026-12-10T00:00:00Z",
    ...overrides,
  };
}

afterEach(() => vi.unstubAllGlobals());

describe("customer quote page", () => {
  it("shows a loading state first", () => {
    mockApi([{ path: "/quotations/q-1/", hang: true }]);
    render(<QuoteDetailPage />);
    expect(screen.getByText(/Loading quote/)).toBeInTheDocument();
  });

  it.each([
    [404, { detail: "Not found." }, "Not found."],
    [401, { detail: "Authentication credentials were not provided." }, "Authentication credentials"],
    [500, null, "Request failed (500)"],
  ])("shows the error for a %i response", async (status, body, text) => {
    mockApi([{ path: "/quotations/q-1/", status, body }]);
    render(<QuoteDetailPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent(text);
    expect(screen.queryAllByRole("button")).toHaveLength(0);
  });

  it("lets the customer accept a quoted price, then shows the delivery form", async () => {
    const calls = mockApi([
      { path: "/quotations/q-1/", body: quote() },
      { method: "POST", path: "/quotations/q-1/accept/", body: quote({ status: "accepted" }) },
    ]);
    render(<QuoteDetailPage />);
    expect(await screen.findAllByText("₹1,240")).toHaveLength(2); // at the top and in the price box
    fireEvent.click(screen.getByRole("button", { name: /accept/i }));
    expect(await screen.findByText(/Current Status:/)).toHaveTextContent("Accepted");
    expect(calls.some((c) => c.method === "POST" && c.path === "/quotations/q-1/accept/")).toBe(true);
    expect(screen.queryByRole("button", { name: /accept/i })).not.toBeInTheDocument();
  });

  it("only enables the revision request once notes are written", async () => {
    mockApi([{ path: "/quotations/q-1/", body: quote() }]);
    render(<QuoteDetailPage />);
    const submit = await screen.findByRole("button", { name: /revision/i });
    expect(submit).toBeDisabled();
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "Please quote 20% infill" } });
    expect(submit).toBeEnabled();
  });

  it("shows a validation error from the accept call and keeps the actions", async () => {
    mockApi([
      { path: "/quotations/q-1/", body: quote() },
      { method: "POST", path: "/quotations/q-1/accept/", status: 422, body: { detail: "This quote has expired." } },
    ]);
    render(<QuoteDetailPage />);
    fireEvent.click(await screen.findByRole("button", { name: /accept/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("This quote has expired.");
    expect(screen.getByRole("button", { name: /accept/i })).toBeEnabled();
  });

  it.each(["submitted", "under_review", "expired", "rejected"] as const)(
    "offers no actions while the quote is %s",
    async (status) => {
      mockApi([{ path: "/quotations/q-1/", body: quote({ status, final_total_inr: null }) }]);
      render(<QuoteDetailPage />);
      expect(await screen.findByText(/Current Status:/)).toHaveTextContent(statusLabel(status));
      expect(screen.queryAllByRole("button")).toHaveLength(0);
    }
  );
});
