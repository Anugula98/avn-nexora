import { expect, test } from "@playwright/test";

test.describe("Phase 5D – B2B Portal & Support Ticket Creation", () => {
  test("B2B portal renders business registration and enterprise enquiry form", async ({ page }) => {
    await page.goto("/b2b");
    await expect(page.getByRole("heading", { name: /B2B & Enterprise Portal/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /Register Organisation/i })).toBeVisible();
    await expect(page.getByRole("button", { name: /Submit Enquiry/i })).toBeVisible();
  });

  test("Support center renders KB search and ticket creation form", async ({ page }) => {
    await page.goto("/support");
    await expect(page.getByRole("heading", { name: /Support & Help Center/i })).toBeVisible();
    await expect(page.getByPlaceholder(/Search help articles/i)).toBeVisible();
    await expect(page.getByRole("button", { name: /Submit Ticket/i })).toBeVisible();
  });
});
