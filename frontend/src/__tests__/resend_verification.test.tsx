import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import LoginPage from "@/app/login/page";
import RegisterPage from "@/app/register/page";
import VerifyEmailPage from "@/app/verify-email/page";
import { ApiError, apiRequest } from "@/services/api";

vi.mock("@/services/api", async (original) => ({
  ...(await original<typeof import("@/services/api")>()),
  apiRequest: vi.fn(),
}));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

const SENT = "If this address has an account, we have sent a new link.";
const RESEND = "/auth/verify-email/resend/";
const button = () => screen.queryByRole("button", { name: "Send the email again" });
const type = (label: RegExp, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

function answer(path: string, reply: () => unknown) {
  vi.mocked(apiRequest).mockImplementation((async (called: string) => {
    if (called === RESEND) return { detail: SENT };
    if (called === path) return reply();
    throw new Error(`unexpected call: ${called}`);
  }) as typeof apiRequest);
}

function expectSentTo(email: string) {
  expect(apiRequest).toHaveBeenCalledWith(RESEND, {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

afterEach(() => vi.mocked(apiRequest).mockReset());

it("offers the email again after signing up, for the address that signed up", async () => {
  answer("/auth/register/", () => ({ detail: "Registration successful.", user: {} }));
  render(<RegisterPage />);
  expect(button()).toBeNull();
  type(/^Email/, "new@example.com");
  type(/^Password/, "long-enough-password");
  fireEvent.click(screen.getByRole("button", { name: "Register" }));
  await screen.findByText(/Registration successful/);
  type(/^Email/, "typed-later@example.com");
  fireEvent.click(button()!);
  expect(await screen.findByText(SENT)).toBeInTheDocument();
  expectSentTo("new@example.com");
});

it("offers the email again when sign-in is refused for that reason only", async () => {
  let code = "";
  answer("/auth/login/", () => {
    throw new ApiError("Refused.", 400, code ? { detail: "Refused.", code } : { detail: "Refused." });
  });
  render(<LoginPage />);
  type(/^Email/, "new@example.com");
  type(/^Password/, "a-password");
  fireEvent.click(screen.getByRole("button", { name: "Sign In" }));
  await screen.findByText("Refused.");
  expect(button()).toBeNull();

  code = "email_not_verified";
  fireEvent.click(screen.getByRole("button", { name: "Sign In" }));
  await vi.waitFor(() => expect(button()).not.toBeNull());
  fireEvent.click(button()!);
  expect(await screen.findByText(SENT)).toBeInTheDocument();
  expectSentTo("new@example.com");
});

it("lets a customer with an expired link type an address on the verify page", async () => {
  answer("", () => undefined);
  render(<VerifyEmailPage />);
  expect(button()).toBeDisabled();
  type(/^Your email address/, "new@example.com");
  fireEvent.click(button()!);
  expect(await screen.findByText(SENT)).toBeInTheDocument();
  expectSentTo("new@example.com");
});

it("shows why the email could not be sent again", async () => {
  vi.mocked(apiRequest).mockRejectedValue(new ApiError("Too many requests.", 429));
  render(<VerifyEmailPage />);
  type(/^Your email address/, "new@example.com");
  fireEvent.click(button()!);
  expect(await screen.findByRole("alert")).toHaveTextContent("Too many requests.");
});
