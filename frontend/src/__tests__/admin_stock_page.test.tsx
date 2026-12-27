import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import AdminInventoryPage from "@/app/admin/inventory/page";

afterEach(() => vi.unstubAllGlobals());

it.each([
  [202, { status: "pending" }, /has not changed yet\. A second person must approve/],
  [200, { quantity_on_hand: 5 }, /^Stock changed\.$/],
])("tells staff what happened to their stock change (%i)", async (status, body, text) => {
  vi.stubGlobal(
    "fetch",
    vi.fn((_url: string, init?: RequestInit) =>
      Promise.resolve(
        init?.method === "POST"
          ? new Response(JSON.stringify(body), { status })
          : new Response("[]", { status: 200 })
      )
    )
  );
  render(<AdminInventoryPage />);
  for (const [label, value] of [["Variant ID", "1"], ["Warehouse ID", "1"], ["Quantity Delta", "5"]]) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  }
  fireEvent.click(screen.getByRole("button", { name: "Adjust Stock" }));
  expect(await screen.findByText(text)).toBeInTheDocument();
});
