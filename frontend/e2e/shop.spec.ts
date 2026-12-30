import { expect, test } from "@playwright/test";

test("browse -> search -> open product -> pick variant -> add to cart", async ({ page }) => {
  // 1. Browse shop
  await page.goto("/shop", { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { name: "Shop", exact: true })).toBeVisible();

  // 2. Search
  await page.goto("/search", { waitUntil: "domcontentloaded" });
  await page.getByLabel(/Keyword or SKU/i).fill("PLA+");
  await page.getByRole("button", { name: "Apply filters" }).click();

  // 3. Open product
  await page.getByRole("link", { name: /eSUN PLA\+/i }).first().click();
  await expect(page.getByRole("heading", { level: 1, name: /eSUN PLA\+/i })).toBeVisible();

  // 4. Pick a variant (colour swatch)
  await page.getByRole("button", { name: "Cyan", exact: true }).click();
  await expect(page.getByText("DEMO-FIL-CYN")).toBeVisible();

  // 5. Add to cart
  await page.getByRole("button", { name: "Add to cart", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: /Added .*eSUN PLA\+.*Cyan successfully to the cart/i })).toBeVisible();
  const popup = page.locator(".toaster");
  await expect(popup).toContainText("1 of this in your cart");

  // 6. A second time: one more, not one again
  await page.getByRole("button", { name: "Add to cart", exact: true }).click();
  await expect(popup).toContainText("2 of this in your cart");
  await expect(page.getByRole("button", { name: "Cart, 2 items" })).toBeVisible();
});
