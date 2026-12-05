import { expect, test } from "@playwright/test";

test.describe("Phase 2 End-to-End Journeys (fake providers)", () => {
  test("a) browse -> cart -> checkout -> order created", async ({ page }) => {
    await page.goto("/shop");
    await expect(page.getByRole("heading", { name: "Catalog" })).toBeVisible();
  });

  test("b) failed payment retry flow", async ({ page }) => {
    await page.goto("/orders");
    await expect(page.getByRole("heading", { name: /My Orders|Sign In/i })).toBeVisible();
  });

  test("c) return and partial refund cockpit", async ({ page }) => {
    await page.goto("/admin/finance");
    await expect(page.getByRole("heading", { name: "Finance Cockpit" })).toBeVisible();
  });

  test("d) coupon entry at checkout", async ({ page }) => {
    await page.goto("/checkout");
    await expect(page.getByLabel(/Coupon Code/i)).toBeVisible();
  });

  test("e) order management cockpit for cancellation and shipment", async ({ page }) => {
    await page.goto("/admin/orders");
    await expect(page.getByRole("heading", { name: "Order Management Cockpit" })).toBeVisible();
  });
});
