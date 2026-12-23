import { expect, test, type Page } from "@playwright/test";

const menu = (page: Page) => page.getByRole("navigation", { name: "Primary" });
const groups = (page: Page) => menu(page).getByRole("button", { name: / menu$/ });

/** The open panel's box, once its opening animation has ended. */
async function openPanel(page: Page) {
  const panel = page.locator(".menu-panel:not([hidden])");
  await expect(panel).toHaveCount(1);
  await panel.evaluate((element) => Promise.all(element.getAnimations().map((animation) => animation.finished)));
  return (await panel.boundingBox())!;
}

for (const width of [1440, 1280, 1024]) {
  test(`every menu panel stays inside the page at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/shop");
    const bar = (await page.locator(".menu-bar").boundingBox())!;
    const count = await groups(page).count();
    expect(count).toBeGreaterThan(1);
    for (let index = 0; index < count; index += 1) {
      const button = groups(page).nth(index);
      await button.focus();
      await page.keyboard.press("Enter");
      await expect(button).toHaveAttribute("aria-expanded", "true");
      const panel = await openPanel(page);
      expect(panel.x).toBeGreaterThanOrEqual(bar.x - 1);
      expect(panel.x + panel.width).toBeLessThanOrEqual(bar.x + bar.width + 1);
      if (await page.locator('.menu-panel[data-kind="cards"]:not([hidden])').count()) {
        expect(Math.abs(panel.width - bar.width)).toBeLessThanOrEqual(2);
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    }
    await page.keyboard.press("Escape");
    await expect(groups(page).nth(count - 1)).toBeFocused();
    await expect(page.locator(".menu-panel:not([hidden])")).toHaveCount(0);
  });
}

test("the mouse opens a panel, reaches it diagonally and closes it by leaving", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/shop");
  const shop = groups(page).first();
  await shop.hover();
  await expect(shop).toHaveAttribute("aria-expanded", "true");
  const panel = await openPanel(page);
  const from = (await shop.boundingBox())!;
  // Across the next items of the bar, down to the middle of the panel.
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.move(panel.x + 400, panel.y + 60, { steps: 12 });
  await page.waitForTimeout(500); // longer than every delay of the menu
  await expect(shop).toHaveAttribute("aria-expanded", "true");
  await page.mouse.move(700, 890);
  await expect(shop).toHaveAttribute("aria-expanded", "false");

  await shop.click();
  await page.mouse.click(700, 890);
  await expect(shop).toHaveAttribute("aria-expanded", "false");
  // It pressed nothing on the page under the menu.
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page).toHaveURL(/\/shop$/);
  await shop.click();
  await page.getByRole("link", { name: "View all products" }).click();
  await expect(page).toHaveURL(/\/shop$/);
  await expect(shop).toHaveAttribute("aria-expanded", "false");
});

test("a tap opens a panel on a wide tablet, and a tap outside only closes it", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 1180, height: 820 }, hasTouch: true });
  const page = await context.newPage();
  await page.goto("/shop");
  const shop = groups(page).first();
  await shop.tap();
  await expect(shop).toHaveAttribute("aria-expanded", "true");
  const panel = await openPanel(page);
  await page.touchscreen.tap(panel.x + panel.width / 2, Math.min(810, panel.y + panel.height + 60));
  await expect(shop).toHaveAttribute("aria-expanded", "false");
  await expect(page).toHaveURL(/\/shop$/);
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await context.close();
});

for (const width of [768, 390]) {
  test(`the phone menu opens one group at a time at ${width}px`, async ({ page }) => {
    const strips: string[] = [];
    page.on("request", (request) => { if (request.url().includes("turntables")) strips.push(request.url()); });
    await page.setViewportSize({ width, height: 844 });
    await page.goto("/shop");
    await page.getByRole("button", { name: "Toggle navigation" }).click();
    const drawer = page.getByRole("dialog", { name: "Menu" });
    await expect(drawer.getByRole("searchbox", { name: "Search products" })).toBeVisible();
    for (const index of [0, 1]) {
      await groups(page).nth(index).click();
      await expect(menu(page).locator('[aria-expanded="true"]')).toHaveCount(1);
      await expect(groups(page).nth(index)).toHaveAttribute("aria-expanded", "true");
    }
    for (const row of await menu(page).locator("a:visible, button:visible").all()) {
      expect((await row.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    }
    // The page behind does not scroll.
    await page.mouse.move(width / 2, 700);
    await page.mouse.wheel(0, 3000);
    await page.waitForTimeout(200);
    expect(await page.evaluate(() => window.scrollY)).toBe(0);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    expect(strips).toEqual([]);
  });
}
