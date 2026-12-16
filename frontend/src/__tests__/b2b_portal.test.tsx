import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import B2BPortalPage from "@/app/b2b/page";
import { mockApi } from "@/test/mockApi";

afterEach(() => vi.unstubAllGlobals());

const ORG = {
  organisation: { id: "org-1", legal_name: "DEMO Robotics Pvt Ltd", gstin: "27AABCU9603R1ZM", status: "pending" },
  membership: { role: "owner" },
};

describe("B2B portal", () => {
  it("shows the organisation as soon as it is registered", async () => {
    // Signed in, no organisation yet.
    const firstCalls = mockApi([
      { path: "/cart/badges/", body: { authenticated: true, cart_count: 0, wishlist_count: 0 } },
      { path: "/b2b/organisations/me/", status: 404, body: { detail: "Not a member of any organisation." } },
    ]);
    render(<B2BPortalPage />);
    await waitFor(() => expect(firstCalls.some((c) => c.path === "/b2b/organisations/me/")).toBe(true));

    // From now on the backend has the organisation.
    mockApi([
      { method: "POST", path: "/b2b/organisations/register/", status: 201, body: { legal_name: ORG.organisation.legal_name, status: "pending" } },
      { path: "/b2b/organisations/me/", body: ORG },
    ]);
    const fill = (placeholder: string | RegExp, value: string) =>
      fireEvent.change(screen.getByPlaceholderText(placeholder), { target: { value } });
    fill("Legal Company Name", ORG.organisation.legal_name);
    fill(/15-char GSTIN/, ORG.organisation.gstin);
    fill("Address Line 1", "Plot 42, DEMO MIDC");
    fill("City", "Pune");
    fireEvent.change(screen.getByLabelText("State"), { target: { value: "Maharashtra" } });
    fill("PIN Code", "411018");
    fireEvent.click(screen.getByRole("button", { name: "Register Organisation" }));

    expect(await screen.findByRole("heading", { name: ORG.organisation.legal_name })).toBeInTheDocument();
    expect(screen.getByText(/GSTIN: 27AABCU9603R1ZM/)).toBeInTheDocument();
  });
});
