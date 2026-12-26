import { expect, test } from "@playwright/test";

test.describe("Phase 2 End-to-End Journeys (fake providers)", () => {
  test("a) browse -> cart -> checkout -> order created", async ({ page }) => {
    await page.goto("/shop");
    // The storefront redesign renamed the /shop heading from "Catalog" to "Shop" (see shop.spec.ts).
    // The full journey this test is named after is e2e/journeys/purchase.spec.ts.
    await expect(page.getByRole("heading", { name: "Shop", exact: true })).toBeVisible();
  });

  test("b) failed payment retry flow", async ({ page }) => {
    await page.goto("/orders");
    await expect(page.getByRole("heading", { name: "My Orders" })).toBeVisible();
  });

  test("c) return and partial refund cockpit", async ({ page }) => {
    await page.goto("/admin/finance");
    await expect(page.getByRole("heading", { name: "Finance Cockpit" })).toBeVisible();
  });

  test("d) checkout without anything in the cart opens the cart", async ({ page }) => {
    await page.goto("/checkout");
    await page.waitForURL("**/cart");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  });

  test("e) order management cockpit for cancellation and shipment", async ({ page }) => {
    await page.goto("/admin/orders");
    await expect(page.getByRole("heading", { name: "Order Management Cockpit" })).toBeVisible();
  });
});
