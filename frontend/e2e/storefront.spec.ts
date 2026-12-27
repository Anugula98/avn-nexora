import { expect, test } from "@playwright/test";

for (const [label, width, height] of [
  ["desktop", 1440, 1000],
  ["tablet", 768, 1024],
  ["mobile", 360, 780],
] as const) {
  test(`published storefront at ${label} width`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("From first layer to finished part.");
    await expect(page.getByRole("link", { name: "Explore the shop" })).toHaveAttribute("href", "/shop");
    // Hidden from screen readers once the 3D printer has replaced it.
    await expect(page.getByRole("img", { name: /print head forming a cyan prototype/i, includeHidden: true })).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);

    if (process.env.STOREFRONT_SCREENSHOT_DIR) {
      await page.screenshot({
        path: `${process.env.STOREFRONT_SCREENSHOT_DIR}/home-${label}.png`,
        fullPage: true,
        animations: "disabled",
      });
    }

    const navigation = page.getByRole("navigation", { name: "Primary" });
    if (label !== "desktop") {
      const toggle = page.getByRole("button", { name: "Toggle navigation" });
      await toggle.click();
      await expect(navigation).toBeVisible();
    }
    const shop = navigation.getByRole("button", { name: "Shop menu" });
    await shop.click();
    await expect(shop).toHaveAttribute("aria-expanded", "true");
    await shop.press("Escape");
    await expect(shop).toHaveAttribute("aria-expanded", "false");
    await expect(shop).toBeFocused();
  });
}

test("header search preserves the query and cart shows its empty state", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("searchbox", { name: "Search products" }).fill("unique test query");
  await page.getByRole("button", { name: "Submit search" }).click();
  await expect(page).toHaveURL(/\/search\?q=unique\+test\+query/);
  await expect(page.getByRole("heading", { name: "No matching products" })).toBeVisible();
  await page.getByRole("button", { name: "Cart", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Your cart" })).toBeVisible();
  await expect(page.getByText("Your cart is empty.")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("reduced motion keeps the static hero image", async ({ browser }) => {
  const context = await browser.newContext({ reducedMotion: "reduce" });
  const page = await context.newPage();
  await page.goto("/");
  await expect(page.locator('[data-hero3d="off"]')).toBeVisible();
  await expect(page.getByRole("img", { name: /print head forming a cyan prototype/i })).toBeVisible();
  await expect(page.locator(".h3d canvas[role=img]")).toHaveCount(0);
  await context.close();
});

test("footer shows policies and the year alongside the CMS link groups", async ({ page }) => {
  await page.goto("/");
  const footer = page.getByRole("contentinfo");
  // Only a published policy has a link.
  const published = await (await page.request.get("/api/v1/cms/legal/")).json() as { slug: string }[];
  await expect(footer.getByRole("link", { name: "Returns & Refunds Policy" })).toHaveCount(published.some((item) => item.slug === "returns") ? 1 : 0);
  await expect(footer.getByText(`© ${new Date().getFullYear()} AVN Nexora`)).toBeVisible();
});

test("reduced motion keeps product photos and offers no 3D view", async ({ browser }) => {
  const context = await browser.newContext({ reducedMotion: "reduce" });
  const page = await context.newPage();
  await page.goto("/products/demo-pla-plus-filament");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("button", { name: "View in 3D" })).toHaveCount(0);
  await expect(page.locator("main canvas")).toHaveCount(0);
  await context.close();
});

test("an open product page follows stock changes", async ({ page }) => {
  // The page itself is cached; the browser asks the API for the current stock.
  await page.route("**/api/v1/catalog/products/demo-pla-plus-filament/", async (route) => {
    const response = await route.fetch();
    const product = await response.json();
    for (const variant of product.variants) variant.stock_status = "out_of_stock";
    await route.fulfill({ response, json: product });
  });
  await page.goto("/products/demo-pla-plus-filament");
  await expect(page.getByRole("heading", { name: "Black is out of stock" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Add to cart", exact: true })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Notify me" })).toBeVisible();
});
