import { expect, test } from "@playwright/test";
import { DEMO_PASSWORD, demoUser } from "./support/helpers";

test.describe("Phase 3C – Custom Print Upload, Preview & Configure", () => {
  test("a visitor uploads a model on a phone, signs in to ask for a price, and finds the model again", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/custom-print");

    await expect(page.getByRole("heading", { name: /Custom 3D Printing/i })).toBeVisible();
    await expect(page.getByRole("group", { name: "Material" })).toBeVisible();

    const asciiStl = Buffer.from(
      [
        "solid cube",
        "facet normal 0 0 1",
        "outer loop",
        "vertex 0 0 0",
        "vertex 10 0 0",
        "vertex 0 10 0",
        "endloop",
        "endfacet",
        "endsolid cube",
      ].join("\n"),
      "utf-8"
    );

    // Once the 3D view is ready it holds the name too, for screen readers.
    const fileName = page.getByText("test-cube.stl", { exact: true }).and(page.locator(":not(.sr-only)"));
    await page.locator("#model-file-input").setInputFiles({
      name: "test-cube.stl",
      mimeType: "model/stl",
      buffer: asciiStl,
    });

    await expect(fileName).toBeVisible({ timeout: 15000 });
    await page.getByRole("button", { name: "PETG" }).click();
    await page.getByRole("button", { name: "Request a quotation" }).click();
    await page.locator("form").getByRole("link", { name: "Sign in" }).click();
    await page.waitForURL("**/login?next=/custom-print");
    const customer = demoUser("customer2");
    await page.getByLabel("Email").fill(customer.email);
    await page.getByLabel("Password", { exact: true }).fill(DEMO_PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
    await page.waitForURL("**/custom-print");
    await expect(fileName).toBeVisible({ timeout: 15000 });
    await expect(page.getByRole("button", { name: "PETG" })).toHaveAttribute("aria-pressed", "true");
  });
});
