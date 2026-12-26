import { expect, test } from "@playwright/test";

test.describe("Phase 5D – B2B Portal & Support Ticket Creation", () => {
  test("Corporate Orders shows one form at a time, and old links open the right one", async ({ page }) => {
    await page.goto("/b2b#register-business");
    await expect(page.getByRole("heading", { level: 1, name: "Corporate Orders" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Register business" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Send enquiry" })).toHaveCount(0);
    await page.goto("/b2b#enterprise-enquiry");
    await expect(page.getByRole("button", { name: "Send enquiry" })).toBeVisible();
  });

  test("Support shows the search and the form", async ({ page }) => {
    await page.goto("/support");
    await expect(page.getByRole("heading", { name: "How can we help?" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Send to support" })).toBeVisible();
  });
});
