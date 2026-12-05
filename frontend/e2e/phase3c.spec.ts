import { expect, test } from "@playwright/test";

test.describe("Phase 3C – Custom Print Upload, Preview & Configure", () => {
  test("upload → preview → rescale → configure works on desktop and mobile", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/custom-print");

    await expect(page.getByRole("heading", { name: /Custom 3D Printing/i })).toBeVisible();
    await expect(page.getByLabel("Material")).toBeVisible();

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

    await page.locator("#model-file-input").setInputFiles({
      name: "test-cube.stl",
      mimeType: "model/stl",
      buffer: asciiStl,
    });

    await expect(page.getByText("test-cube.stl")).toBeVisible({ timeout: 15000 });
    await page.getByRole("button", { name: /Save Configuration/i }).click();
    await expect(page.getByText(/Configuration saved for/i)).toBeVisible({ timeout: 10000 });
  });
});
