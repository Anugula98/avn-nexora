import { expect, type Locator, type Page } from "@playwright/test";
import { demoBuyer } from "./helpers";

type Buyer = ReturnType<typeof demoBuyer>;

/**
 * Checkout fills in a signed-in customer's details by itself. When they arrive while `fill` is
 * working, the text lands behind them and the box holds both: then fill it again.
 */
async function fillIn(box: Locator, text: string) {
  await expect(async () => {
    await box.fill(text);
    await expect(box).toHaveValue(text, { timeout: 500 });
  }).toPass();
}

/** Browse → product → add to cart → checkout totals → confirmed order with payment step. */
export async function guestCheckout(page: Page, buyer: Buyer, coupon = "", product: RegExp = /eSUN PLA\+/i) {
  await page.goto("/shop", { waitUntil: "domcontentloaded" });
  const productLink = page.getByRole("link", { name: product }).first();
  if (!(await productLink.isVisible({ timeout: 15_000 }).catch(() => false))) {
    await page.reload({ waitUntil: "domcontentloaded" });
  }
  await expect(productLink).toBeVisible({ timeout: 20_000 });
  await productLink.click();
  await expect(page.getByRole("heading", { level: 1, name: product })).toBeVisible();
  // On a phone or tablet the bar at the bottom of the screen has a second button.
  await page.getByRole("button", { name: "Add to cart", exact: true }).first().click();
  await expect(page.getByRole("status").filter({ hasText: "Added" })).toBeVisible();

  await page.goto("/cart");
  await page.getByRole("link", { name: /Proceed to Checkout/i }).click();
  await fillIn(page.getByLabel("Email"), buyer.email);
  await fillIn(page.getByLabel("Full name"), buyer.name);
  await fillIn(page.getByLabel("Mobile number"), buyer.phone);
  await fillIn(page.getByLabel("Flat, house number and street"), buyer.line1);
  await fillIn(page.getByLabel("City"), buyer.city);
  await page.getByLabel("State").selectOption(buyer.state);
  await fillIn(page.getByLabel("PIN code"), buyer.pin);
  if (coupon) await page.getByLabel(/Coupon Code/i).fill(coupon);
  await page.getByRole("button", { name: "Continue to review" }).click();
  const confirm = page.getByRole("button", { name: "Place order and pay" });
  await expect(confirm).toBeVisible();
  const totals = {
    subtotal: await amount(page, /^Subtotal/),
    discount: coupon ? await amount(page, "Discount") : 0,
  };
  const placed = page.waitForResponse((r) => r.url().endsWith("/confirm/") && r.ok());
  await page.getByRole("checkbox", { name: /I am 18 or older/ }).check();
  await confirm.click();

  await expect(page.getByRole("heading", { name: /^Pay ₹/ })).toBeVisible();
  const { order } = await (await placed).json();
  // A guest sees this code after paying.
  return { orderNumber: order.order_number as string, token: order.lookup_token as string, totals };
}

/** Reads a "₹1,234.00" amount from the totals row whose label is `label`. */
async function amount(page: Page, label: string | RegExp): Promise<number> {
  const row = page.locator("div").filter({ has: page.getByText(label, { exact: true }) }).last();
  const text = (await row.textContent()) ?? "";
  return Number(text.replace(/[^0-9.]/g, ""));
}

export async function payWithTestCheckout(page: Page) {
  const verified = page.waitForResponse((r) => r.url().includes("/payments/verify/"));
  await page.getByRole("button", { name: "Simulate successful payment" }).click();
  // The checkout has a page for the paid order; a quotation shows a message in its place.
  await expect(page.getByRole("heading", { name: /Your order is paid/ })
    .or(page.getByRole("status").filter({ hasText: "Payment confirmed." }))).toBeVisible();
  return (await (await verified).json()) as { provider_order_id: string; provider_payment_id: string };
}

export async function trackAsGuest(page: Page, buyer: Buyer, order: { orderNumber: string; token: string }) {
  await page.goto(`/tracking?order=${order.orderNumber}`);
  await page.getByLabel("Email for guest orders").fill(buyer.email);
  await page.getByLabel("Guest tracking code").fill(order.token);
  await page.getByRole("button", { name: "Track order" }).click();
}
