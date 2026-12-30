import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import CheckoutPage from "@/app/checkout/page";
import { AddressBook } from "@/components/address/AddressBook";
import { stateAfterPinChange, stateForPin } from "@/components/address/pinState";
import { StateSelect } from "@/components/address/StateSelect";
import { STATES } from "@/components/address/states";
import type { Address } from "@/services/auth";
import { mockApi } from "@/test/mockApi";

const router = vi.hoisted(() => ({ push: () => undefined, replace: () => undefined }));
vi.mock("next/navigation", () => ({ useRouter: () => router, usePathname: () => "/checkout" }));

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

  it("adds an address in a dialog that keeps the form when the server refuses it", async () => {
    mockApi([list, { method: "POST", path: "/auth/addresses/", status: 400, body: { detail: "DEMO: wrong PIN code." } }]);
    render(<AddressBook />);
    await screen.findByRole("list", { name: "Saved addresses" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Add an address" }));
    const dialog = within(screen.getByRole("dialog", { name: "Add an address" }));
    fireEvent.change(dialog.getByLabelText("City"), { target: { value: "Pune" } });
    fireEvent.submit(dialog.getByRole("button", { name: "Add Address" }).closest("form")!);
    expect(await dialog.findByRole("alert")).toHaveTextContent("DEMO: wrong PIN code.");
    expect(dialog.getByLabelText("City")).toHaveValue("Pune");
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

describe("state from the PIN code", () => {
  it("knows clear prefixes and leaves shared or incomplete ones to the customer", () => {
    expect(["110001", "403001", "411018", "560001", "737101"].map(stateForPin))
      .toEqual(["Delhi", "Goa", "Maharashtra", "Karnataka", "Sikkim"]);
    expect(["", "56", "056001", "605001", "682555", "999999"].map(stateForPin)).toEqual(["", "", "", "", "", ""]);
  });

  it("follows the PIN but keeps a state the customer chose", () => {
    expect(stateAfterPinChange("", "560", "")).toBe("Karnataka");
    expect(stateAfterPinChange("560001", "411018", "Karnataka")).toBe("Maharashtra");
    expect(stateAfterPinChange("560001", "605001", "Karnataka")).toBe("");
    expect(stateAfterPinChange("56", "560", "Tamil Nadu")).toBe("Tamil Nadu");
  });
});

describe("state dropdown", () => {
  it("offers every state, and the PIN code only suggests names it has", () => {
    render(<StateSelect aria-label="State" value="" onChange={() => {}} required />);
    const select = screen.getByRole("combobox", { name: "State" });
    expect(within(select).getAllByRole("option").map((o) => o.textContent)).toEqual(["Select state", ...STATES]);
    expect(select).toBeInvalid(); // the browser stops an empty choice before it is sent
    for (let prefix = 100; prefix < 1000; prefix++) {
      const state = stateForPin(`${prefix}001`);
      if (state) expect(STATES).toContain(state);
    }
  });

  it("still shows a saved state with an older spelling", () => {
    render(<StateSelect aria-label="State" value="Orissa" onChange={() => {}} />);
    expect(screen.getByLabelText("State")).toHaveValue("Orissa");
  });
});

describe("checkout with saved addresses", () => {
  const STREET = "Flat, house number and street";
  const session = {
    session_token: "tok-1", subtotal_inr: "1.00", discount_inr: "0.00", cgst_inr: "0.00", sgst_inr: "0.00",
    igst_inr: "0.00", tax_inr: "0.00", shipping_inr: "0.00", total_inr: "1.00", coupon_code: "", expected_delivery_date: "2027-01-08",
  };
  const routes = [
    signedIn, list,
    { method: "POST", path: "/checkout/sessions/", status: 201, body: session },
    { method: "POST", path: "/checkout/sessions/tok-1/confirm/", status: 400, body: { detail: "stop" } },
  ];
  async function confirm() {
    fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: "buyer@demo.invalid" } });
    fireEvent.click(screen.getByRole("button", { name: "Continue to review" }));
    const pay = await screen.findByRole("button", { name: "Place order and pay" });
    fireEvent.click(screen.getByRole("checkbox", { name: /I am 18 or older/ }));
    return pay;
  }

  /** What was sent with the order. Not simply the last request: a slow page can still ask for something after it. */
  const orderSent = (calls: ReturnType<typeof mockApi>) => calls.find((call) => call.path.endsWith("/confirm/"))?.body;

  it("fills in the default address and does not offer to save it again", async () => {
    const calls = mockApi(routes);
    render(<CheckoutPage />);
    await waitFor(() => expect(screen.getByRole("radio", { name: /^Home/ })).toBeChecked());
    expect(screen.queryByLabelText(STREET)).not.toBeInTheDocument(); // nothing to type
    expect(screen.getByLabelText("Mobile number")).toHaveValue("9000000000");
    fireEvent.click(await confirm());
    expect(screen.queryByLabelText(/Save this address/)).not.toBeInTheDocument();
    await waitFor(() => expect(orderSent(calls)).toEqual({ acknowledge_changes: false }));
  });

  it("edits a saved address, for this order and in the account", async () => {
    const calls = mockApi([...routes, { method: "PATCH", path: "/auth/addresses/1/", body: {} }]);
    render(<CheckoutPage />);
    const edit = await screen.findByRole("button", { name: "Edit Home" });
    fireEvent.change(screen.getByLabelText(/^Email/), { target: { value: "buyer@demo.invalid" } });
    fireEvent.click(edit);
    expect(screen.getByRole("radio", { name: /^Home/ })).toBeChecked();
    expect(screen.getByRole("heading", { name: "Edit “Home”" })).toHaveFocus();
    const street = () => screen.getByLabelText(STREET);
    expect(street()).toHaveValue("1 DEMO Road");
    fireEvent.change(street(), { target: { value: "wrong" } });
    fireEvent.click(screen.getByRole("button", { name: "Cancel changes" }));
    expect(screen.queryByLabelText(STREET)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Edit Home" }));
    expect(street()).toHaveValue("1 DEMO Road");
    fireEvent.change(street(), { target: { value: "2 DEMO Road" } });
    expect(calls.some((call) => call.path === "/checkout/sessions/")).toBe(false); // neither button sends the form
    fireEvent.click(screen.getByRole("button", { name: "Save and continue" }));
    await screen.findByRole("heading", { name: "Check your order" });
    const sent = (path: string) => calls.find((call) => call.path === path && call.method !== "GET")?.body;
    expect(sent("/auth/addresses/1/")).toMatchObject({ line1: "2 DEMO Road" });
    expect(sent("/checkout/sessions/")).toMatchObject({ address: { line1: "2 DEMO Road" } });
  });

  it("offers to save a new address and sends the choice with the order", async () => {
    const calls = mockApi(routes);
    render(<CheckoutPage />);
    await waitFor(() => expect(screen.getByRole("radio", { name: /^Home/ })).toBeChecked());
    fireEvent.click(screen.getByRole("radio", { name: /^A new address/ }));
    const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
    expect(screen.getByLabelText(STREET)).toHaveValue("");
    expect(screen.getByLabelText("Full name")).toHaveValue("DEMO Buyer");
    type(STREET, "9 NEW Road");
    type("PIN code", "411018");
    type("City", "Pune");
    expect(screen.getByLabelText(/Save this address/)).not.toBeChecked(); // never ticked beforehand
    fireEvent.click(screen.getByLabelText(/Save this address/));
    fireEvent.click(await confirm());
    await waitFor(() => expect(orderSent(calls)).toEqual({ acknowledge_changes: false, save_address: true }));
  });

  it("fills in the account email, and the state once the PIN is entered", async () => {
    mockApi([signedIn, { ...list, body: [] }, { path: "/auth/me/", body: { user: { email: "me@demo.invalid" } } }]);
    render(<CheckoutPage />);
    expect(screen.getByLabelText("State")).toHaveValue("");
    await waitFor(() => expect(screen.getByLabelText("Email")).toHaveValue("me@demo.invalid"));
    fireEvent.change(screen.getByLabelText("PIN code"), { target: { value: "411018" } });
    expect(screen.getByLabelText("State")).toHaveValue("Maharashtra");
  });

  it("never overwrites what the customer already typed", async () => {
    mockApi(routes);
    render(<CheckoutPage />);
    fireEvent.change(screen.getByLabelText(STREET), { target: { value: "Typed first" } });
    expect(await screen.findByRole("radio", { name: /^A new address/ })).toBeChecked();
    expect(screen.getByLabelText(STREET)).toHaveValue("Typed first");
  });
});
