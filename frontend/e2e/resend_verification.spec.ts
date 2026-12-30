import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// L-58: a customer who lost the verification email can ask for it again. The address is new on
// every run because one address gets at most three emails an hour.
test("a new customer asks for the verification email again", async ({ page }, info) => {
  const email = `resend-${Date.now()}-${info.workerIndex}@demo.avnnexora.invalid`;
  const password = `E2e-${crypto.randomUUID()}`;
  const again = page.getByRole("button", { name: "Send the email again" });

  // Five requests a minute are allowed per visitor; CI repeats this test from one computer.
  const part = () => 1 + Math.floor(Math.random() * 254);
  await page.setExtraHTTPHeaders({ "X-Forwarded-For": `10.${part()}.${part()}.${part()}` });

  await page.goto("/register");
  await page.getByLabel("Full name").fill("DEMO New Customer");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Phone").fill("9876543210");
  await page.getByLabel(/^Password/).fill(password);
  await page.getByRole("checkbox", { name: /I am 18 or older/ }).check();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();
  await again.click();
  await expect(page.getByText(/we have sent a new link/)).toBeVisible();
  const axe = await new AxeBuilder({ page }).include("main").analyze();
  expect(axe.violations).toEqual([]);

  await page.goto("/login");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign In" }).click();
  await expect(page.getByText("Please verify your email address before logging in.")).toBeVisible();
  await again.click();
  await expect(page.getByText(/we have sent a new link/)).toBeVisible();

  await page.goto("/verify-email");
  await page.getByLabel("Your email address").fill(email);
  await again.click();
  await expect(page.getByText(/we have sent a new link/)).toBeVisible();
  // The fourth within an hour is refused.
  await again.click();
  await expect(page.getByText(/Too many requests/)).toBeVisible();
});
