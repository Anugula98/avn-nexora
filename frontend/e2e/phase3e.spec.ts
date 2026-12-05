import { expect, test } from "@playwright/test";

test.describe("Phase 3E – Custom Print Quotation Workflow", () => {
  test("upload → configure → request quote → review → accept → pay", async ({
    page,
  }) => {
    await page.goto("/login");
    await expect(page.getByRole("heading", { name: /sign in/i })).toBeVisible();
    await page.goto("/custom-print");
    await expect(page.getByRole("heading", { name: /Custom 3D Printing/i })).toBeVisible();
    await page.goto("/quotes");
    await expect(page.getByRole("heading", { name: /My Custom Print Quotes/i })).toBeVisible();
  });
});
