import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GuestOnly } from "@/components/account/GuestOnly";
import { Header } from "@/components/layout/Header";
import { apiRequest } from "@/services/api";

vi.mock("next/navigation", () => ({ usePathname: () => "/cart", useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/services/api", async (original) => ({ ...(await original<typeof import("@/services/api")>()), apiRequest: vi.fn() }));

const shopKnows = (authenticated: boolean) => vi.mocked(apiRequest).mockResolvedValue({ authenticated, cart_count: 0, wishlist_count: 2 });

beforeEach(() => { vi.mocked(apiRequest).mockReset(); });
afterEach(() => { vi.mocked(apiRequest).mockReset(); });

describe("the phone menu", () => {
  async function openMenu() {
    render(<Header />);
    fireEvent.click(screen.getByRole("button", { name: "Toggle navigation" }));
    const menu = await screen.findByRole("dialog", { name: "Menu" });
    await within(menu).findByRole("link", { name: "Wishlist (2)" }); // the shop has answered
    return within(menu);
  }

  it("offers to sign in to a guest", async () => {
    shopKnows(false);
    expect((await openMenu()).getByRole("link", { name: "Sign In" })).toHaveAttribute("href", "/login?next=%2Fcart");
  });

  it("does not ask a signed-in customer to sign in", async () => {
    shopKnows(true);
    const menu = await openMenu();
    expect(menu.queryByRole("link", { name: "Sign In" })).toBeNull();
    expect(menu.getByRole("link", { name: "Account" })).toBeInTheDocument();
  });
});

describe("the sign-in page", () => {
  it("lets a signed-in customer go on instead of showing the form", async () => {
    shopKnows(true);
    render(<GuestOnly next="/cart"><p>the form</p></GuestOnly>);
    expect(await screen.findByRole("heading", { name: "You are signed in" })).toBeInTheDocument();
    expect(screen.queryByText("the form")).toBeNull();
    expect(screen.getByRole("link", { name: "Continue" })).toHaveAttribute("href", "/cart");
  });

  it("shows the form to a guest and when the shop does not answer", async () => {
    vi.mocked(apiRequest).mockRejectedValue(new Error("offline"));
    render(<GuestOnly next="/cart"><p>the form</p></GuestOnly>);
    await waitFor(() => expect(apiRequest).toHaveBeenCalled());
    expect(screen.getByText("the form")).toBeInTheDocument();
  });
});
