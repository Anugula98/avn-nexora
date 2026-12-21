import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import AccountPage from "@/app/account/page";
import { downloadBlob } from "@/lib/download";
import { mockApi, type MockRoute } from "@/test/mockApi";

vi.mock("next/navigation", () => ({ usePathname: () => "/account", useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/lib/download", () => ({ downloadBlob: vi.fn() }));
afterEach(() => { vi.unstubAllGlobals(); vi.clearAllMocks(); });

async function openPage(roles: string[], ...routes: MockRoute[]) {
  const calls = mockApi([
    { path: "/auth/me/", body: { user: { id: 1, email: "buyer@demo.invalid", full_name: "DEMO Buyer", phone: "", roles, mfa_enabled: false } } },
    { path: "/auth/addresses/", body: [] },
    ...routes,
  ]);
  render(<AccountPage />);
  await screen.findByText("Your data");
  return calls;
}

it("saves a file with everything the API returns", async () => {
  await openPage(["Customer"], { path: "/auth/me/export/", body: { profile: { email: "buyer@demo.invalid" } } });
  fireEvent.click(screen.getByRole("button", { name: "Download my data" }));
  await waitFor(() => expect(downloadBlob).toHaveBeenCalledWith(expect.any(Blob), "avn-nexora-my-data.json"));
});

it("deletes only after the password, and says so", async () => {
  const calls = await openPage(["Customer"], { method: "POST", path: "/auth/me/delete/", body: { status: "deleted" } });
  fireEvent.click(screen.getByRole("button", { name: "Delete my account" }));
  expect(calls.some((call) => call.path === "/auth/me/delete/")).toBe(false);
  fireEvent.change(screen.getByLabelText(/Your password/), { target: { value: "secret" } });
  fireEvent.click(screen.getByRole("button", { name: "Delete for ever" }));
  expect(await screen.findByRole("heading", { name: "Account deleted" })).toBeInTheDocument();
  expect(calls.find((call) => call.path === "/auth/me/delete/")?.body).toEqual({ password: "secret" });
});

it("keeps the account and shows the reason when the password is wrong", async () => {
  await openPage(["Customer"], { method: "POST", path: "/auth/me/delete/", status: 403, body: { detail: "Invalid password." } });
  fireEvent.click(screen.getByRole("button", { name: "Delete my account" }));
  fireEvent.change(screen.getByLabelText(/Your password/), { target: { value: "wrong" } });
  fireEvent.click(screen.getByRole("button", { name: "Delete for ever" }));
  expect(await screen.findByText("Invalid password.")).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Account deleted" })).not.toBeInTheDocument();
});

it("offers staff the download but not the deletion", async () => {
  await openPage(["Admin"]);
  expect(screen.getByRole("button", { name: "Download my data" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Delete my account" })).not.toBeInTheDocument();
});
