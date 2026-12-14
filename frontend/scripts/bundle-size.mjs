// First-load JavaScript per route, measured against a running production build.
//   node scripts/bundle-size.mjs [baseUrl] [outFile]
// `next build` no longer prints sizes, so this reads the <script> tags of the server HTML (what the
// browser must load before hydration) and gzips each file. Scripts fetched later, such as the lazy
// three.js chunks, are measured in a real browser after the page has settled.
import fs from "node:fs";
import path from "node:path";
import { gzipSync } from "node:zlib";
import { chromium } from "playwright";

const base = (process.argv[2] ?? "http://localhost:3000").replace(/\/$/, "");
const outFile = process.argv[3];
const products = await (await fetch(`${base}/api/v1/catalog/products/`)).json();
const bySlug = (type) => products.results.find((product) => product.product_type === type)?.slug;
const routes = ["/", "/shop", `/products/${bySlug("printer")}`, `/products/${bySlug("filament")}`, "/custom-print"];

const sizes = new Map();
async function gzipKb(url) {
  if (!sizes.has(url)) {
    const body = Buffer.from(await (await fetch(url)).arrayBuffer());
    sizes.set(url, gzipSync(body).length / 1024);
  }
  return sizes.get(url);
}
async function total(urls) {
  const each = await Promise.all([...urls].map(gzipKb));
  return Number(each.reduce((sum, kb) => sum + kb, 0).toFixed(1));
}

const browser = await chromium.launch({ args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
const rows = [];
for (const route of routes) {
  const html = await (await fetch(base + route)).text();
  const first = new Set(
    [...html.matchAll(/<script[^>]+src="([^"]+\.js[^"]*)"[^>]*>/g)]
      .filter((match) => !/nomodule/i.test(match[0]))
      .map((match) => new URL(match[1], base).toString()),
  );
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const loaded = new Set();
  page.on("response", (response) => {
    if (response.request().resourceType() === "script") loaded.add(response.url());
  });
  await page.goto(base + route, { waitUntil: "load" });
  await page.waitForTimeout(6000);
  await page.close();
  const later = [...loaded].filter((url) => !first.has(url));
  const row = { route, first_load_kb_gzip: await total(first), later_kb_gzip: await total(later) };
  rows.push(row);
  console.log(JSON.stringify(row));
}
await browser.close();
if (outFile) {
  fs.mkdirSync(path.dirname(path.resolve(outFile)), { recursive: true });
  fs.writeFileSync(outFile, JSON.stringify({ base, ran_at: new Date().toISOString(), rows }, null, 2));
}
