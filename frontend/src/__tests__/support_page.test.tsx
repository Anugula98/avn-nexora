import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { SupportCenter } from "@/components/support/SupportCenter";
import { apiRequest } from "@/services/api";
import type { HelpArticle, SupportTicket } from "@/services/responses";

vi.mock("@/services/api", async (original) => ({
  ...(await original<typeof import("@/services/api")>()),
  apiRequest: vi.fn(),
}));

const ticket = (id: string, subject: string): SupportTicket => ({
  id, ticket_number: `SUP-${id}`, subject, category: "technical", status: "open", messages: [],
});

const contact = { email: "", phone: "", city: "", address: "", gstin: "", support_hours: "", social: [] };
const answer = (id: string, title: string, body: string, topic_name: string): HelpArticle => ({ id, title, body, topic_name, topic_icon: "help", category: "order", summary: "" });

it("filters the answers by word and by topic", () => {
  vi.mocked(apiRequest).mockResolvedValue({ authenticated: false, cart_count: 0, wishlist_count: 0 });
  render(<SupportCenter contact={contact} answers={[
    answer("1", "How can I pay?", "By UPI or card.", "Payments"), answer("2", "Which files can I send?", "STL and OBJ.", "Printing"),
  ]} />);
  const search = screen.getByRole("searchbox", { name: "Search help answers" });
  fireEvent.change(search, { target: { value: "upi" } });
  expect(screen.getByText("How can I pay?")).toBeInTheDocument();
  expect(screen.queryByText("Which files can I send?")).not.toBeInTheDocument();
  fireEvent.change(search, { target: { value: "zebra" } });
  expect(screen.getByText(/No answer matches/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Printing" }));
  expect(screen.getByText("Which files can I send?")).toBeInTheDocument();
  expect(screen.queryByText("How can I pay?")).not.toBeInTheDocument();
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

  render(<SupportCenter answers={[]} contact={contact} />);
  await vi.waitFor(() => expect(apiRequest).toHaveBeenCalledWith("/support/tickets/"));
  fireEvent.change(screen.getByLabelText("Subject"), { target: { value: "New problem" } });
  fireEvent.change(screen.getByLabelText("What happened?"), { target: { value: "It clicks." } });
  fireEvent.click(screen.getByRole("button", { name: "Send to support" }));
  expect(await screen.findByText(/SUP-2 — New problem/)).toBeInTheDocument();

  sendList([ticket("1", "Old problem")]); // asked for before the new ticket existed
  expect(await screen.findByText(/SUP-1 — Old problem/)).toBeInTheDocument();
  expect(screen.getByText(/SUP-2 — New problem/)).toBeInTheDocument();
});
