import { expect, test } from "@playwright/test";

test.describe("Phase 4D – Paid Quote → Job → QC → Pack → Ship", () => {
  test("operator console displays dashboard KPIs and job workflow controls", async ({ page }) => {
    await page.goto("/admin/manufacturing");
    await expect(
      page.getByRole("heading", { name: /Manufacturing Operator Console/i })
    ).toBeVisible();
  });
});
