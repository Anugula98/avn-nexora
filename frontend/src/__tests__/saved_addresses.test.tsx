import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import CheckoutPage from "@/app/checkout/page";
import { AddressBook } from "@/components/address/AddressBook";
import type { Address } from "@/services/auth";
import { mockApi } from "@/test/mockApi";

const home: Address = {
  id: 1, label: "Home", recipient_name: "DEMO Buyer", phone: "9000000000", line1: "1 DEMO Road", line2: "Flat 2",
  city: "Pune", state: "Maharashtra", pin_code: "411001", is_default: true, created_at: "", updated_at: "",
};
const office: Address = { ...home, id: 2, label: "Office", line1: "2 DEMO Road", is_default: false };
const signedIn = { path: "/cart/badges/", body: { authenticated: true, cart_count: 1, wishlist_count: 0 } };
const list = { path: "/auth/addresses/", body: [home, office] };

afterEach(() => vi.unstubAllGlobals());

describe("address book", () => {
  it("shows the full address, marks the default and edits one", async () => {
    const calls = mockApi([list, { method: "PATCH", path: "/auth/addresses/2/", body: office }]);
    render(<AddressBook />);
    const rows = within(await screen.findByRole("list", { name: "Saved addresses" })).getAllByRole("listitem");
    expect(rows[0]).toHaveTextContent("Default");
    expect(rows[0]).toHaveTextContent("1 DEMO Road, Flat 2");
    expect(rows[1]).not.toHaveTextContent("Office — DEMO BuyerDefault");

    fireEvent.click(screen.getByRole("button", { name: "Edit Office, 2 DEMO Road" }));
    fireEvent.change(screen.getByLabelText("City"), { target: { value: "Mumbai" } });
    fireEvent.click(screen.getByRole("button", { name: "Save Changes" }));
    expect(await screen.findByText("Address updated.")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PATCH")?.body).toMatchObject({ city: "Mumbai", line1: "2 DEMO Road" });
  });

  it("reloads when the customer returns to the tab", async () => {
    const calls = mockApi([list]);
    render(<AddressBook />);
    await screen.findByRole("list", { name: "Saved addresses" });
    const before = calls.length;
    fireEvent.focus(window);
    await waitFor(() => expect(calls.length).toBe(before + 1));
  });

  it("says when addresses could not be loaded instead of claiming there are none", async () => {
    mockApi([{ path: "/auth/addresses/", status: 500, body: { detail: "DEMO failure" } }]);
    render(<AddressBook />);
    expect(await screen.findByRole("alert")).toHaveTextContent("DEMO failure");
    expect(screen.queryByText("No saved addresses yet.")).not.toBeInTheDocument();
  });
});

describe("checkout with saved addresses", () => {
  const session = {
    session_token: "tok-1", subtotal_inr: "1.00", discount_inr: "0.00", cgst_inr: "0.00", sgst_inr: "0.00",
    igst_inr: "0.00", tax_inr: "0.00", shipping_inr: "0.00", total_inr: "1.00", estimated_days: 3,
  };
  const routes = [
    signedIn, list,
    { method: "POST", path: "/checkout/sessions/", status: 201, body: session },
    { method: "POST", path: "/checkout/sessions/tok-1/confirm/", status: 400, body: { detail: "stop" } },
  ];
  async function confirm() {
    fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: "buyer@demo.invalid" } });
    fireEvent.click(screen.getByRole("button", { name: /Calculate Shipping/ }));
    return screen.findByRole("button", { name: /Confirm Order/ });
  }

  it("fills in the default address and does not offer to save it again", async () => {
    const calls = mockApi(routes);
    render(<CheckoutPage />);
    await waitFor(() => expect(screen.getByLabelText("Address")).toHaveValue("1 DEMO Road"));
    expect(screen.getByLabelText("Saved delivery address")).toHaveValue("1");
    fireEvent.click(await confirm());
    expect(screen.queryByLabelText(/Save this address/)).not.toBeInTheDocument();
    await waitFor(() => expect(calls.at(-1)?.body).toEqual({ acknowledge_changes: false }));
  });

  it("offers to save a new address and sends the choice with the order", async () => {
    const calls = mockApi(routes);
    render(<CheckoutPage />);
    await waitFor(() => expect(screen.getByLabelText("Address")).toHaveValue("1 DEMO Road"));
    fireEvent.change(screen.getByLabelText("Address"), { target: { value: "9 NEW Road" } });
    const button = await confirm();
    expect(screen.getByLabelText(/Save this address/)).toBeChecked();
    fireEvent.click(button);
    await waitFor(() => expect(calls.at(-1)?.body).toEqual({ acknowledge_changes: false, save_address: true }));
  });

  it("never overwrites what the customer already typed", async () => {
    mockApi(routes);
    render(<CheckoutPage />);
    fireEvent.change(screen.getByLabelText("Address"), { target: { value: "Typed first" } });
    expect(await screen.findByLabelText("Saved delivery address")).toHaveValue("");
    expect(screen.getByLabelText("Address")).toHaveValue("Typed first");
  });
});
