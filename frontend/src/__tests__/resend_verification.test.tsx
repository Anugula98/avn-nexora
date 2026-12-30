import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { SignInForm } from "@/components/account/SignInForm";
import { RegisterForm } from "@/components/account/RegisterForm";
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
  render(<RegisterForm next="/account" policies={[]} />);
  expect(button()).toBeNull();
  type(/^Full name/, "New Customer");
  type(/^Email/, "new@example.com");
  type(/^Phone/, "9876543210");
  type(/^Password/, "long-enough-password");
  fireEvent.click(screen.getByRole("checkbox", { name: /I am 18 or older/ }));
  fireEvent.click(screen.getByRole("button", { name: "Create account" }));
  await screen.findByRole("heading", { name: "Check your email" });
  fireEvent.click(button()!);
  expect(await screen.findByText(SENT)).toBeInTheDocument();
  expectSentTo("new@example.com");
});

it("offers the email again when sign-in is refused for that reason only", async () => {
  let code = "";
  answer("/auth/login/", () => {
    throw new ApiError("Refused.", 400, code ? { detail: "Refused.", code } : { detail: "Refused." });
  });
  render(<SignInForm next="/account" />);
  type(/^Email/, "new@example.com");
  type(/^Password/, "a-password");
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  await screen.findByText("Email or password is not right.");
  expect(button()).toBeNull();

  code = "email_not_verified";
  type(/^Password/, "a-password"); // the email stayed in its box
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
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
