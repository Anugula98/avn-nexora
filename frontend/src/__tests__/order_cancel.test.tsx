import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import OrdersPage from "@/app/orders/page";
import { apiRequest } from "@/services/api";

vi.mock("@/services/api", async (original) => ({
  ...(await original<typeof import("@/services/api")>()),
  apiRequest: vi.fn(),
}));

const order = (status: string) => ({
  id: 1, order_number: "AVN-1", status, total_inr: "805.82", created_at: "", lines: [],
});

describe("cancelling an order", () => {
  beforeEach(() => {
    vi.mocked(apiRequest).mockReset();
  });

  it.each([
    ["paid", /₹805\.82 will be refunded/],
    ["pending_payment", /^Order AVN-1 is cancelled\.$/],
  ])("tells the customer what happens to a %s order", async (status, message) => {
    vi.mocked(apiRequest).mockImplementation(async (path: string) =>
      path.endsWith("/cancel/") ? order("cancelled") : [order(status)]
    );
    render(<OrdersPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Cancel Order" }));
    expect(await screen.findByRole("status")).toHaveTextContent(message);
  });
});
