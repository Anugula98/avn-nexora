import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import StaffOrdersPage from "@/app/admin/orders/page";

const order = (id: number) => ({
  id, order_number: `AVN-${id}`, customer_email: `buyer${id}@example.com`, status: "paid", total_inr: "100.00", created_at: "2026-12-14T10:00:00Z",
});

/** Answers only when the test says so, by the address that was asked for. */
function heldApi() {
  const waiting: { url: string; answer: (rows: object[]) => Promise<void> }[] = [];
  vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL) => new Promise<Response>((resolve) => {
    waiting.push({ url: String(input), answer: (rows) => act(async () => resolve(Response.json(rows))) });
  })));
  return (part: string) => waiting.find((call) => call.url.includes(part))!;
}
const search = (text: string) => {
  fireEvent.change(screen.getByPlaceholderText(/Search order/), { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: "Filter" }));
};

afterEach(() => vi.unstubAllGlobals());

describe("staff order list", () => {
  it("takes no click on a row while a new list is on its way", async () => {
    const call = heldApi();
    render(<StaffOrdersPage />);
    await call("/admin/orders/").answer([order(1), order(2)]);
    screen.getAllByRole("button", { name: "Create Shipment" }).forEach((button) => expect(button).toBeEnabled());

    search("AVN-2");
    screen.getAllByRole("button", { name: /Create Shipment|Manage/ }).forEach((button) => expect(button).toBeDisabled());
    await call("q=AVN-2").answer([order(2)]);
    expect(screen.queryByText("AVN-1")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create Shipment" })).toBeEnabled();
  });

  it("keeps the newest search when an older answer comes late", async () => {
    const call = heldApi();
    render(<StaffOrdersPage />);
    search("AVN-1");
    search("AVN-2");
    await call("q=AVN-2").answer([order(2)]);
    await call("q=AVN-1").answer([order(1)]);
    await call("/admin/orders/").answer([order(1), order(2), order(3)]);
    expect(screen.getByText("AVN-2")).toBeInTheDocument();
    expect(screen.queryByText("AVN-1")).not.toBeInTheDocument();
    expect(screen.queryByText("AVN-3")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Create Shipment" })).toBeEnabled();
  });
});
