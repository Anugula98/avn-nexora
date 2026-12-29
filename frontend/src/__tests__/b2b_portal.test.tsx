import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CorporateOrders } from "@/components/b2b/CorporateOrders";
import { mockApi } from "@/test/mockApi";

afterEach(() => vi.unstubAllGlobals());

const ORG = {
  organisation: { id: "org-1", legal_name: "DEMO Robotics Pvt Ltd", gstin: "27AABCU9603R1ZM", status: "pending" },
  membership: { role: "owner" },
};

const contact = { email: "", phone: "", city: "", address: "", gstin: "", support_hours: "", social: [] };
const prices = {
  label: "PLA+", spool_size: "1 kg", rows: [
    { spools: 1, price_inr: "599.00", each_inr: "599.00", saving_inr: "0.00", name: "PLA+", slug: "pla" },
    { spools: 5, price_inr: "2799.00", each_inr: "559.80", saving_inr: "196.00", name: "PLA+ 5", slug: "pla-5" },
  ],
};
const guest = { path: "/cart/badges/", body: { authenticated: false, cart_count: 0, wishlist_count: 0 } };

describe("Corporate orders", () => {
  it("sends the enquiry with the quantity in its message", async () => {
    const calls = mockApi([guest, { method: "POST", path: "/b2b/enquiries/", status: 201, body: { id: "E-1" } }]);
    render(<CorporateOrders prices={null} contact={contact} />);
    const fill = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
    fill("Company name", "DEMO Ltd");
    fill("Contact name", "Asha");
    fill("Work email", "a@example.com");
    fill("Quantity", "11 to 50");
    fill("What do you need?", "Clips in black PETG");
    fireEvent.click(screen.getByRole("button", { name: "Send enquiry" }));
    expect(await screen.findByText(/Ref: E-1/)).toBeInTheDocument();
    expect(calls.find((c) => c.path === "/b2b/enquiries/")?.body).toEqual({
      company_name: "DEMO Ltd", contact_name: "Asha", email: "a@example.com", enquiry_type: "manufacturing",
      message: "Quantity: 11 to 50\n\nClips in black PETG",
    });
  });

  it("shows what a pack saves, from the prices it is given", () => {
    mockApi([guest]);
    render(<CorporateOrders prices={prices} contact={contact} />);
    expect(screen.getByText(/You save ₹196 on 5 single spools/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View the 5 pack" })).toHaveAttribute("href", "/products/pla-5");
    fireEvent.click(screen.getByRole("button", { name: /^1 spool/ }));
    expect(screen.getByText("Single spool price")).toBeInTheDocument();
  });

  it("offers the biggest pack that is in stock, and an offer for one that is not", () => {
    mockApi([guest]);
    const big = { spools: 10, price_inr: "5499.00", each_inr: "549.90", saving_inr: "491.00", name: "PLA+ 10", slug: "pla-10", in_stock: false };
    render(<CorporateOrders prices={{ ...prices, rows: [...prices.rows, big] }} contact={contact} />);
    expect(screen.getByRole("link", { name: "View the 5 pack" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^10 spools/ }));
    expect(screen.getByText(/Out of stock now/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "View the 10 pack" })).toBeNull();
  });

  it("opens the form that the address names", () => {
    mockApi([guest]);
    window.location.hash = "#register-business";
    render(<CorporateOrders prices={null} contact={contact} />);
    expect(screen.getByLabelText("GSTIN")).toBeInTheDocument();
    window.location.hash = "#enterprise-enquiry";
    fireEvent(window, new Event("hashchange"));
    expect(screen.getByLabelText("Company name")).toBeInTheDocument();
    window.location.hash = "";
  });

  it("shows the organisation as soon as it is registered", async () => {
    // Signed in, no organisation yet.
    const firstCalls = mockApi([
      { path: "/cart/badges/", body: { authenticated: true, cart_count: 0, wishlist_count: 0 } },
      { path: "/b2b/organisations/me/", status: 404, body: { detail: "Not a member of any organisation." } },
    ]);
    render(<CorporateOrders prices={null} contact={contact} />);
    fireEvent.click(screen.getByRole("button", { name: "Register your business" }));
    await waitFor(() => expect(firstCalls.some((c) => c.path === "/b2b/organisations/me/")).toBe(true));

    // From now on the backend has the organisation.
    mockApi([
      { method: "POST", path: "/b2b/organisations/register/", status: 201, body: { legal_name: ORG.organisation.legal_name, status: "pending" } },
      { path: "/b2b/organisations/me/", body: ORG },
    ]);
    const fill = (label: string, value: string) =>
      fireEvent.change(screen.getByLabelText(label), { target: { value } });
    fill("Legal company name", ORG.organisation.legal_name);
    fill("GSTIN", ORG.organisation.gstin);
    fill("Address", "Plot 42, DEMO MIDC");
    fill("City", "Pune");
    fireEvent.change(screen.getByLabelText("State"), { target: { value: "Maharashtra" } });
    fill("PIN Code", "411018");
    fireEvent.click(screen.getByRole("button", { name: "Register business" }));

    expect(await screen.findByRole("heading", { name: ORG.organisation.legal_name })).toBeInTheDocument();
    expect(screen.getByText(/GSTIN: 27AABCU9603R1ZM/)).toBeInTheDocument();
  });
});
