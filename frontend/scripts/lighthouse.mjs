// Lighthouse for the F3 key pages against the running e2e stack.
//   node scripts/lighthouse.mjs [baseUrl] [outFile]
// Uses Playwright's Chromium (CHROME_PATH overrides). Records accessibility for every page and
// performance + lab Core Web Vitals for home, category and product, in mobile and desktop modes.
import fs from "node:fs";
import path from "node:path";
import * as chromeLauncher from "chrome-launcher";
import lighthouse from "lighthouse";
import desktopConfig from "lighthouse/core/config/desktop-config.js";
import { chromium } from "playwright";

const base = (process.argv[2] ?? "http://localhost:3000").replace(/\/$/, "");
const outFile = process.argv[3] ?? "lighthouse-results.json";

const products = await (await fetch(`${base}/api/v1/catalog/products/`)).json();
const first = products.results[0];
const pages = [
  { name: "home", path: "/", perf: true },
  { name: "category", path: `/categories/${first.category_slug}`, perf: true },
  { name: "product", path: `/products/${first.slug}`, perf: true },
  { name: "checkout", path: "/checkout", perf: false },
  { name: "upload", path: "/custom-print", perf: false },
];

const chrome = await chromeLauncher.launch({
  chromePath: process.env.CHROME_PATH ?? chromium.executablePath(),
  chromeFlags: ["--headless=new", "--no-sandbox"],
});
const results = [];
try {
  for (const mode of ["mobile", "desktop"]) {
    for (const page of pages) {
      const categories = page.perf ? ["accessibility", "performance"] : ["accessibility"];
      const runnerResult = await lighthouse(
        `${base}${page.path}`,
        { port: chrome.port, output: "json", logLevel: "error", onlyCategories: categories },
        mode === "desktop" ? desktopConfig : undefined,
      );
      const lhr = runnerResult.lhr;
      const metric = (id) => lhr.audits[id]?.numericValue;
      const row = {
        mode,
        page: page.name,
        url: page.path,
        accessibility: Math.round(lhr.categories.accessibility.score * 100),
        performance: lhr.categories.performance ? Math.round(lhr.categories.performance.score * 100) : null,
        lcp_ms: page.perf ? Math.round(metric("largest-contentful-paint")) : null,
        cls: page.perf ? Number(metric("cumulative-layout-shift")?.toFixed(3)) : null,
        tbt_ms: page.perf ? Math.round(metric("total-blocking-time")) : null,
        fcp_ms: page.perf ? Math.round(metric("first-contentful-paint")) : null,
        failed_a11y: Object.values(lhr.audits)
          .filter((a) => a.score === 0 && lhr.categories.accessibility.auditRefs.some((r) => r.id === a.id))
          .map((a) => a.id),
        top_opportunities: page.perf
          ? Object.values(lhr.audits)
              .filter((a) => a.details?.type === "opportunity" && (a.numericValue ?? 0) > 100)
              .sort((a, b) => (b.numericValue ?? 0) - (a.numericValue ?? 0))
              .slice(0, 4)
              .map((a) => `${a.id} (${Math.round(a.numericValue)} ms)`)
          : [],
      };
      results.push(row);
      console.log(JSON.stringify(row));
    }
  }
} finally {
  await chrome.kill();
}
fs.mkdirSync(path.dirname(path.resolve(outFile)), { recursive: true });
fs.writeFileSync(outFile, JSON.stringify({ base, ran_at: new Date().toISOString(), results }, null, 2));
