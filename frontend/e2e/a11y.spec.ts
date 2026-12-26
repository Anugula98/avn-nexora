import fs from "node:fs";
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { demoBuyer, demoUser, putSomethingInTheCart, useRole } from "./support/helpers";
import { guestCheckout, payWithTestCheckout } from "./support/shop";

// Key public pages; "@product" and "@category" resolve to the first product in the catalogue, and "@order" to the customer's latest order.
const PAGES = [
  "/", "/shop", "@category", "@product", "/search?q=pla", "/cart", "/checkout", "/custom-print",
  "/personalised", "/compare", "/wishlist", "/tracking", "/quotes", "/b2b", "/support", "/login",
  "/register", "/forgot-password", "/blog", "/legal/returns",
];
// Pages that only show their content to a signed-in customer.
const ACCOUNT_PAGES = ["/account", "/orders", "@order", "/account/invoices", "/account/returns", "/account/models"];
const THEMES = ["light", "dark"] as const;
const OUT = path.join(__dirname, "..", "test-results", "axe");
// Checked on top of WCAG A/AA: one top-level <main>, and a page heading.
const EXTRA_RULES = ["landmark-no-duplicate-main", "landmark-main-is-top-level", "page-has-heading-one"];

/** The customer's latest order. On a fresh shop no other test may have placed one yet, so this places it. */
async function latestOrder(page: Page): Promise<string> {
  const response = await page.request.get("/api/v1/orders/");
  expect(response.ok()).toBeTruthy();
  const orders = (await response.json()) as { order_number: string }[];
  if (orders.length > 0) return orders[0].order_number;
  const buyer = { ...demoBuyer("a11y"), email: demoUser("customer").email };
  // Another test using the same demo customer can clear the shared cart mid-checkout.
  const { orderNumber } = await guestCheckout(page, buyer).catch(() => guestCheckout(page, buyer));
  await payWithTestCheckout(page);
  return orderNumber;
}

async function resolve(page: Page, route: string): Promise<string> {
  if (!route.startsWith("@")) return route;
  if (route === "@order") return `/orders/${await latestOrder(page)}`;
  const product = (await (await page.request.get("/api/v1/catalog/products/")).json()).results[0];
  return route === "@product" ? `/products/${product.slug}` : `/categories/${product.category_slug}`;
}

for (const theme of THEMES) {
  test.describe(`axe, ${theme} theme`, () => {
    for (const route of [...PAGES, ...ACCOUNT_PAGES]) {
      test(route, async ({ page }, testInfo) => {
        test.setTimeout(90_000);
        await page.addInitScript((t) => window.localStorage.setItem("avn-theme", t), theme);
        if (ACCOUNT_PAGES.includes(route)) await useRole(page, "customer");
        const url = await resolve(page, route);
        if (route === "/checkout") await putSomethingInTheCart(page); // an empty cart has no checkout
        await page.goto(url);
        await page.locator("h1").first().waitFor({ timeout: 15_000 }).catch(() => undefined);
        if (ACCOUNT_PAGES.includes(route)) await expect(page.locator("main").getByText(/^Loading/)).toHaveCount(0);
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
