import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import ModelsPage from "@/app/account/models/page";
import AccountPage from "@/app/account/page";
import ReturnsPage from "@/app/account/returns/page";
import QuotesPage from "@/app/quotes/page";
import { SupportCenter } from "@/components/support/SupportCenter";
import { quoteSteps, returnSteps } from "@/lib/accountRecords";
import type { CustomerReturn } from "@/services/responses";
import { mockApi } from "@/test/mockApi";

vi.mock("next/navigation", () => ({ usePathname: () => "/quotes", useRouter: () => ({ push: vi.fn() }) }));
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); });

const at = "2026-12-14T10:00:00Z";
const words = (steps: { label: string; state: string }[]) => steps.map((step) => `${step.label}: ${step.state}`);
const item = (changes: Partial<CustomerReturn> = {}): CustomerReturn => ({
  id: 5, order_id: 1, order_number: "AVN-1", created_at: at, status: "approved", return_awb: "", refund_amount_inr: "0.00", ...changes,
});

describe("progress", () => {
  it("shows a new price as still to come after the customer asked for a change", () => {
    const history = [{ to_status: "quoted", created_at: at }, { to_status: "revision_requested", created_at: at }].map((entry, id) => ({ id, from_status: "", reason: "", ...entry }));
    expect(words(quoteSteps({ status: "revision_requested", created_at: at, status_history: history })))
      .toEqual(["Requested: done", "Price ready: next", "Accepted: next", "Paid: next"]);
    expect(words(quoteSteps({ status: "expired", created_at: at, status_history: history })))
      .toEqual(["Requested: done", "Price ready: done", "Expired: stopped"]);
  });
  it("follows a return to its refund or its rejection", () => {
    expect(words(returnSteps(item({ status: "inspected" })))).toEqual(["Requested: done", "Approved: done", "Received: done", "Refunded: next"]);
    expect(words(returnSteps(item({ status: "rejected" })))).toEqual(["Requested: done", "Rejected: stopped"]);
  });
});

it("shows a return with its order, progress and refund", async () => {
  mockApi([{ path: "/returns/", body: [item({ status: "refunded", refund_amount_inr: "100.00" })] }]);
  render(<ReturnsPage />);
  const card = within(await screen.findByRole("group", { name: "Return 5" }));
  expect(card.getByRole("link", { name: "AVN-1" })).toHaveAttribute("href", "/orders/AVN-1");
  expect(card.getByText("Refund ₹100")).toBeInTheDocument();
  expect(within(card.getByRole("list", { name: "Progress of return 5" })).getAllByRole("listitem")).toHaveLength(4);
  expect(screen.queryByText(/updates by itself/)).not.toBeInTheDocument(); // it is finished
});

it("shows the size of a 3D file, and why one was refused", async () => {
  const model = { id: "m", original_name: "cube.stl", size_bytes: 1_572_864, format: "stl", status: "rejected", rejection_reason: "DEMO: not closed.", created_at: at };
  mockApi([{ path: "/printing/files/", body: [model] }]);
  render(<ModelsPage />);
  expect(await screen.findByText("STL file · 1.5 MB")).toBeInTheDocument();
  expect(screen.getByText("DEMO: not closed.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Download model" })).not.toBeInTheDocument();
});

it("shows a new price on the quotations page by itself, and marks the page in the menu", async () => {
  vi.useFakeTimers();
  const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
  const quote = (changes: object) => ({ path: "/quotations/", body: [{ id: "q", quote_number: "QT-1", status: "submitted", created_at: at, final_total_inr: null, status_history: [], ...changes }] });
  mockApi([quote({})]);
  render(<QuotesPage />);
  await pass(0);
  expect(screen.getByText("Price pending")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Quotations" })).toHaveAttribute("aria-current", "page");
  mockApi([quote({ status: "quoted", final_total_inr: "1240.00" })]);
  await pass(10_000);
  expect(screen.getByText("₹1,240")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Price ready (1)" })).toBeInTheDocument();
});

it("shows the support team's answer by itself, without clearing a message being written", async () => {
  vi.useFakeTimers();
  const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
  const server = (messages: object[]) => [
    { path: "/cart/badges/", body: { authenticated: true, cart_count: 0, wishlist_count: 0 } },
    { path: "/support/tickets/", body: [{ id: "1", ticket_number: "SUP-1", subject: "DEMO", category: "technical", status: "open", messages }] },
  ];
  mockApi(server([]));
  render(<SupportCenter answers={[]} contact={{ email: "", phone: "", city: "", address: "", gstin: "", support_hours: "", social: [] }} />);
  await pass(0);
  fireEvent.change(screen.getByLabelText("What happened?"), { target: { value: "Half a sentence" } });
  mockApi(server([{ id: 1, direction: "outbound", body: "DEMO answer", created_at: at }]));
  await pass(10_000);
  expect(screen.getByText("DEMO answer")).toBeInTheDocument();
  expect(screen.getByLabelText("What happened?")).toHaveValue("Half a sentence");
});

it("keeps the account menu away from guests on the public support page", async () => {
  mockApi([{ path: "/cart/badges/", body: { authenticated: false, cart_count: 0, wishlist_count: 0 } }]);
  render(<SupportCenter answers={[]} contact={{ email: "", phone: "", city: "", address: "", gstin: "", support_hours: "", social: [] }} />);
  expect(await screen.findByText(/to see your tickets/)).toBeInTheDocument();
  expect(screen.queryByRole("navigation", { name: "Account menu" })).not.toBeInTheDocument();
});

it("shows who is signed in on the account page", async () => {
  mockApi([
    { path: "/auth/me/", body: { user: { id: 1, email: "buyer@demo.invalid", full_name: "DEMO Buyer", phone: "", roles: ["Customer"], mfa_enabled: false } } },
    { path: "/auth/addresses/", body: [] },
  ]);
  render(<AccountPage />);
  expect(await screen.findByText("buyer@demo.invalid")).toBeInTheDocument();
  expect(screen.getByRole("navigation", { name: "Account menu" })).toBeInTheDocument();
  expect(screen.queryByText(/Roles/)).not.toBeInTheDocument();
});
