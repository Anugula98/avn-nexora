import * as chromeLauncher from "chrome-launcher"; import lighthouse from "lighthouse"; import { chromium } from "playwright";
const chrome = await chromeLauncher.launch({ chromePath: chromium.executablePath(), chromeFlags: ["--headless=new"] });
const { lhr } = await lighthouse(process.argv[2], { port: chrome.port, output: "json", logLevel: "error", onlyCategories: ["performance"] });
for (const id of ["largest-contentful-paint-element", "network-requests"]) {
  const a = lhr.audits[id]; if (!a) continue;
  console.log("==", id, a.displayValue ?? "", a.score);
  for (const it of (a.details?.items ?? []).slice(0, 40)) console.log("  ", JSON.stringify(it).slice(0, 260));
}
await chrome.kill();
