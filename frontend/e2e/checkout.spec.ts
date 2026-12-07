import { expect, test } from "@playwright/test";

test("guest checkout up to payment step", async ({ page }) => {
  await page.goto("/shop", { waitUntil: "domcontentloaded" });
  await page.getByRole("link", { name: /eSUN PLA\+/i }).first().click();
  await page.getByRole("button", { name: /Add to Cart/i }).click();
  await expect(page.getByRole("status")).toContainText("Added");
  await page.goto("/cart", { waitUntil: "domcontentloaded" });
  await page.getByRole("link", { name: /Proceed to Checkout/i }).click();

  await page.getByLabel(/Email/i).fill("guest@avnnexora.in");
  await page.getByLabel(/Recipient Name/i).fill("Guest Buyer");
  await page.getByLabel(/Phone/i).fill("9876543210");
  await page.getByLabel(/^Address$/i).fill("10 MG Road");
  await page.getByLabel(/City/i).fill("Bengaluru");
  await page.getByLabel(/State/i).fill("Karnataka");
  await page.getByLabel(/PIN Code/i).fill("560001");
  await page.getByRole("button", { name: /Calculate Shipping & GST/i }).click();

  await expect(page.getByRole("button", { name: /Confirm Order/i })).toBeVisible();
  await page.getByRole("button", { name: /Confirm Order/i }).click();
  await expect(page.getByText(/Order received/i)).toBeVisible();
});
