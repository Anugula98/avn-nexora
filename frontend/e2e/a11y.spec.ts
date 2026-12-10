import fs from "node:fs";
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Key public pages; "@product" and "@category" resolve to the first product in the catalogue.
const PAGES = [
  "/", "/shop", "@category", "@product", "/search?q=pla", "/cart", "/checkout", "/custom-print",
  "/personalised", "/compare", "/wishlist", "/tracking", "/quotes", "/b2b", "/support", "/login",
  "/register", "/forgot-password",
];
const THEMES = ["light", "dark"] as const;
const OUT = path.join(__dirname, "..", "test-results", "axe");
// Checked on top of WCAG A/AA: one top-level <main>, and a page heading.
const EXTRA_RULES = ["landmark-no-duplicate-main", "landmark-main-is-top-level", "page-has-heading-one"];

async function resolve(page: Page, route: string): Promise<string> {
  if (!route.startsWith("@")) return route;
  const product = (await (await page.request.get("/api/v1/catalog/products/")).json()).results[0];
  return route === "@product" ? `/products/${product.slug}` : `/categories/${product.category_slug}`;
}

for (const theme of THEMES) {
  test.describe(`axe, ${theme} theme`, () => {
    for (const route of PAGES) {
      test(route, async ({ page }, testInfo) => {
        test.setTimeout(90_000);
        await page.addInitScript((t) => window.localStorage.setItem("avn-theme", t), theme);
        const url = await resolve(page, route);
        await page.goto(url);
        await page.locator("h1").first().waitFor({ timeout: 15_000 }).catch(() => undefined);
        const wcag = await new AxeBuilder({ page })
          .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
          .analyze();
        const extra = await new AxeBuilder({ page }).withRules(EXTRA_RULES).analyze();
        const violations = [...wcag.violations, ...extra.violations];

        fs.mkdirSync(OUT, { recursive: true });
        const file = path.join(OUT, `${theme}-${testInfo.project.name || "chromium"}-${route.replace(/[^a-z0-9]+/gi, "_")}.json`);
        fs.writeFileSync(file, JSON.stringify({ route: url, theme, violations: violations.map((v) => ({
          id: v.id, impact: v.impact, nodes: v.nodes.length, target: v.nodes[0]?.target.join(" "),
        })) }, null, 2));

        const blocking = violations
          .filter((v) => v.impact === "serious" || v.impact === "critical")
          .map((v) => `${v.id} (${v.impact}, ${v.nodes.length} nodes) e.g. ${v.nodes[0]?.target.join(" ")}`);
        expect(blocking, blocking.join("\n")).toEqual([]);
      });
    }
  });
}
