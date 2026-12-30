import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ForgotPasswordForm } from "@/components/account/ForgotPasswordForm";
import { RegisterForm } from "@/components/account/RegisterForm";
import { SignInForm } from "@/components/account/SignInForm";
import { searchHint } from "@/components/layout/StoreSearch";
import { aboutGrams, estimateGrams } from "@/lib/printChoices";
import { distanceToFit } from "@/lib/three/distanceToFit";
import { safeNext, signInHref } from "@/lib/safeNext";
import { ApiError, apiRequest } from "@/services/api";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/services/api", async (original) => ({ ...(await original<typeof import("@/services/api")>()), apiRequest: vi.fn() }));

const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const click = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
const refuse = (status: number, details: Record<string, unknown> = {}) => new ApiError(String(details.detail ?? "Refused"), status, details);

afterEach(() => { vi.mocked(apiRequest).mockReset(); push.mockReset(); });

describe("the page after signing in", () => {
  it.each(["//evil.example", "https://evil.example", "/\\evil.example", "/\t/evil.example", "/.//evil.example", "javascript:alert(1)", "/login?next=/cart", "", null])(
    "never leaves the shop: %s", (next) => expect(safeNext(next)).toBe("/account"));
  it("keeps an address of the shop", () => {
    expect(safeNext("/b2b?x=1#register-business")).toBe("/b2b?x=1#register-business");
    expect(signInHref("/cart")).toBe("/login?next=%2Fcart");
    expect(signInHref("/")).toBe("/login");
  });
});

describe("sign in", () => {
  it("asks for the code only when the shop needs it, then opens the page the customer came from", async () => {
    vi.mocked(apiRequest).mockRejectedValueOnce(refuse(400, { detail: "Code required", code: "mfa_required" })).mockResolvedValueOnce({ user: {} });
    render(<SignInForm next="/cart" />);
    expect(screen.queryByLabelText("6-digit code")).not.toBeInTheDocument();
    type("Email", "a@example.com");
    type("Password", "right-password");
    click("Sign in");
    const code = await screen.findByLabelText("6-digit code");
    await vi.waitFor(() => expect(code).toHaveFocus());
    type("6-digit code", "123 456");
    click("Verify and sign in");
    await vi.waitFor(() => expect(push).toHaveBeenCalledWith("/cart"));
    expect(JSON.parse(String(vi.mocked(apiRequest).mock.calls[1][1]?.body))).toEqual({ email: "a@example.com", password: "right-password", totp_code: "123456" });
  });

  it("keeps the email and moves to the message after a wrong password", async () => {
    vi.mocked(apiRequest).mockRejectedValueOnce(refuse(400, { detail: "Invalid email or password." }));
    render(<SignInForm next="/account" />);
    type("Email", "a@example.com");
    type("Password", "wrong");
    click("Sign in");
    const message = await screen.findByText("Email or password is not right.");
    await vi.waitFor(() => expect(message.closest("[data-form-message]")).toHaveFocus());
    expect(screen.getByLabelText("Email")).toHaveValue("a@example.com");
    expect(screen.getByLabelText("Password")).toHaveValue("");
  });

  it("explains too many attempts, and a lost connection", async () => {
    vi.mocked(apiRequest).mockRejectedValueOnce(refuse(429)).mockRejectedValueOnce(new ApiError("Could not reach the server.", 0));
    render(<SignInForm next="/account" />);
    type("Email", "a@example.com");
    type("Password", "x");
    click("Sign in");
    expect(await screen.findByText(/Too many attempts/)).toBeInTheDocument();
    click("Sign in");
    expect(await screen.findByText("Could not reach the server.")).toBeInTheDocument();
  });

  it("shows and hides the password", () => {
    render(<SignInForm next="/account" />);
    fireEvent.click(screen.getByRole("button", { name: /^Show/ }));
    expect(screen.getByLabelText("Password")).toHaveAttribute("type", "text");
    expect(screen.getByLabelText("Password")).toHaveAttribute("autocomplete", "current-password");
  });
});

it("puts each reason of the shop next to its own box", async () => {
  vi.mocked(apiRequest).mockRejectedValueOnce(refuse(400, { email: ["An account with this email already exists."], password: ["This password is too common."] }));
  render(<RegisterForm next="/account" policies={["terms"]} />);
  click("Create account");
  expect(screen.getByLabelText("Full name")).toHaveFocus();
  type("Full name", "Asha");
  type("Email", "a@example.com");
  type("Phone", "+91 98765 43210");
  type("Password", "password123");
  click("Create account");
  expect(screen.getByText("Tick the box to confirm that you are 18 or older.")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("checkbox", { name: /I am 18 or older/ }));
  click("Create account");
  expect(await screen.findByText("An account with this email already exists.")).toBeInTheDocument();
  expect(screen.getByLabelText("Email")).toHaveAccessibleDescription("An account with this email already exists.");
  expect(screen.getByLabelText("Password")).toHaveAccessibleDescription("This password is too common.");
  expect(screen.getByRole("link", { name: "Terms & Conditions" })).toHaveAttribute("href", "/legal/terms");
  expect(screen.queryByRole("link", { name: "Privacy Policy" })).not.toBeInTheDocument();
});

it("says the same after a reset request, whoever asks", async () => {
  vi.mocked(apiRequest).mockResolvedValue({ detail: "ok" });
  render(<ForgotPasswordForm />);
  type("Email", "nobody@example.com");
  click("Send reset link");
  expect(await screen.findByText(/If an account uses/)).toBeInTheDocument();
});

it("names in the search box only what is on sale", () => {
  expect(searchHint(["filament"])).toBe("Search filament…");
  expect(searchHint(["filament", "printer"])).toBe("Search printers, filament…");
  expect(searchHint()).toBe("Search products…");
});

it("estimates a weight only when the volume and the density are known", () => {
  const grams = estimateGrams({ volumeCm3: 35, scalePercent: 100, density: "1.24", infillPercent: 20 })!;
  expect(aboutGrams(grams)).toBe("About 21 g");
  expect(estimateGrams({ volumeCm3: 35, scalePercent: 200, density: "1.24", infillPercent: 20 })).toBeCloseTo(grams * 8);
  expect(estimateGrams({ volumeCm3: 35, scalePercent: 100, density: null, infillPercent: 20 })).toBeNull();
});

it("steps back until the whole model is in the picture", () => {
  const from = [0.706, 0.497, -0.504] as const;
  const cube = distanceToFit({ x: 20, y: 20, z: 20 }, from, 45, 1.3);
  expect(cube).toBeGreaterThan(45);
  expect(cube).toBeLessThan(65);
  expect(distanceToFit({ x: 40, y: 40, z: 40 }, from, 45, 1.3)).toBeCloseTo(cube * 2);
  expect(distanceToFit({ x: 20, y: 20, z: 20 }, from, 45, 0.5)).toBeGreaterThan(cube); // a narrow screen
});
