import { expect, test } from "@playwright/test";

test.describe("Phase 5D – B2B Portal & Support Ticket Creation", () => {
  test("B2B portal renders business registration and enterprise enquiry form", async ({ page }) => {
    await page.goto("/b2b");
    await expect(page.getByRole("heading", { name: /B2B & Enterprise Portal/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /Register Organisation/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /Submit Enquiry/i })).toBeVisible();
  });

  test("Support center renders KB search and ticket creation form", async ({ page }) => {
    // The search shows only when the shop has help articles; the test shop has none.
    await page.route("**/api/v1/support/kb/?*", (route) => route.fulfill({
      json: [{ id: "1", title: "DEMO first layer", category: "technical", summary: "DEMO", body: "DEMO text" }],
    }));
    await page.goto("/support");
    await expect(page.getByRole("heading", { name: /Support & Help Center/i })).toBeVisible();
    await expect(page.getByLabel("Search help articles")).toBeVisible();
    await expect(page.getByText("DEMO first layer")).toBeVisible();
    await expect(page.getByRole("button", { name: /Submit Ticket/i })).toBeVisible();
  });
});
