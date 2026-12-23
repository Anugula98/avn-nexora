import { expect, test } from "@playwright/test";
import { demoBuyer } from "./support/helpers";
import { guestCheckout, payWithTestCheckout } from "./support/shop";

test("guest checkout up to payment step", async ({ page }) => {
  await page.goto("/shop", { waitUntil: "domcontentloaded" });
  await page.getByRole("link", { name: /eSUN PLA\+/i }).first().click();
  await page.getByRole("button", { name: "Add to cart", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: "Added" })).toBeVisible();
  await page.goto("/cart", { waitUntil: "domcontentloaded" });
  await page.getByRole("link", { name: /Proceed to Checkout/i }).click();

  await page.getByLabel(/Email/i).fill("guest@avnnexora.in");
  await page.getByLabel(/Recipient Name/i).fill("Guest Buyer");
  await page.getByLabel(/Phone/i).fill("9876543210");
  await page.getByLabel(/^Address$/i).fill("10 MG Road");
  await page.getByLabel(/City/i).fill("Bengaluru");
  await page.getByLabel(/State/i).selectOption("Karnataka");
  await page.getByLabel(/PIN Code/i).fill("560001");
  await page.getByRole("button", { name: /Calculate total/i }).click();

  await expect(page.getByRole("button", { name: /Confirm Order/i })).toBeVisible();
  await page.getByRole("button", { name: /Confirm Order/i }).click();
  await expect(page.getByText(/Order received/i)).toBeVisible();
});

test("a guest can buy while no picture loads (Cloudinary outage)", async ({ page }) => {
  await page.route("https://res.cloudinary.com/**", (route) => route.abort());
  await page.route("**/media/**", (route) => route.abort());
  await guestCheckout(page, demoBuyer("outage"));
  await payWithTestCheckout(page);
  await page.goto("/shop");
  await expect(page.getByRole("link", { name: /eSUN PLA\+/i }).first()).toBeVisible();
  const broken = () => page.locator("main img").evaluateAll(
    (images) => images.filter((image) => (image as HTMLImageElement).complete && (image as HTMLImageElement).naturalWidth === 0).length,
  );
  await expect.poll(broken).toBe(0);
});
