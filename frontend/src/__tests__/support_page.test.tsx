import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import SupportCenterPage from "@/app/support/page";
import { apiRequest } from "@/services/api";
import type { SupportTicket } from "@/services/responses";

vi.mock("@/services/api", async (original) => ({
  ...(await original<typeof import("@/services/api")>()),
  apiRequest: vi.fn(),
}));

const ticket = (id: string, subject: string): SupportTicket => ({
  id, ticket_number: `SUP-${id}`, subject, category: "technical", status: "open", messages: [],
});

afterEach(() => vi.mocked(apiRequest).mockReset());

it("keeps a new ticket on the page when the first list arrives after it", async () => {
  let sendList: (tickets: SupportTicket[]) => void = () => undefined;
  vi.mocked(apiRequest).mockImplementation((async (path: string, init?: RequestInit) => {
    if (path === "/cart/badges/") return { authenticated: true, cart_count: 0, wishlist_count: 0 };
    if (path !== "/support/tickets/") return [];
    if (init?.method === "POST") return ticket("2", "New problem");
    return new Promise<SupportTicket[]>((resolve) => { sendList = resolve; });
  }) as typeof apiRequest);

  render(<SupportCenterPage />);
  await vi.waitFor(() => expect(apiRequest).toHaveBeenCalledWith("/support/tickets/"));
  fireEvent.change(screen.getByPlaceholderText("Ticket Subject"), { target: { value: "New problem" } });
  fireEvent.change(screen.getByPlaceholderText("Describe your issue"), { target: { value: "It clicks." } });
  fireEvent.click(screen.getByRole("button", { name: "Submit Ticket" }));
  expect(await screen.findByText(/SUP-2 — New problem/)).toBeInTheDocument();

  sendList([ticket("1", "Old problem")]); // asked for before the new ticket existed
  expect(await screen.findByText(/SUP-1 — Old problem/)).toBeInTheDocument();
  expect(screen.getByText(/SUP-2 — New problem/)).toBeInTheDocument();
});
