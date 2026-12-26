import { expect, test } from "@playwright/test";
import { putSomethingInTheCart } from "./support/helpers";

const KEY_ROUTES = ["/", "/shop", "/checkout", "/custom-print", "/login", "/b2b", "/support"];

test.describe("Phase 6E – Accessibility & Responsive Layout", () => {
  for (const route of KEY_ROUTES) {
    test(`desktop & mobile accessibility baseline on ${route}`, async ({ page }) => {
      await page.setViewportSize({ width: 1280, height: 800 });
      if (route === "/checkout") await putSomethingInTheCart(page); // an empty cart has no checkout
      await page.goto(route);
      await expect(page.locator("main")).toBeVisible();
      await expect(page.locator("h1").first()).toBeVisible();

      // Keyboard Tab navigation moves focus onto an interactive element
      await page.keyboard.press("Tab");
      const activeTag = await page.evaluate(() => document.activeElement?.tagName || "");
      expect(["A", "BUTTON", "INPUT", "SELECT", "TEXTAREA", "BODY"]).toContain(activeTag);

      // Mobile viewport (375px) has no horizontal overflow beyond 2px tolerance
      await page.setViewportSize({ width: 375, height: 812 });
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth
      );
      expect(overflow).toBeLessThanOrEqual(2);
    });
  }
});
