import { expect, test, type Page } from "@playwright/test";
import { useRole } from "./support/helpers";
function record(page: Page) {
  const t0 = Date.now(); const log: string[] = []; const add = (s: string) => log.push(`${Date.now() - t0} ${s}`);
  const short = (u: string) => u.replace("http://localhost:3000", "").slice(0, 110);
  const skip = (u: string) => /\/_next\/static\/(css|media)|\/_next\/image|\.(png|jpg|svg|webp|woff2)/.test(u);
  page.on("request", (r) => { if (!skip(r.url())) add(`> ${r.method()} ${short(r.url())}`); });
  page.on("response", (r) => { if (!skip(r.url())) add(`< ${r.status()} ${short(r.url())}`); });
  page.on("requestfailed", (r) => add(`X ${r.method()} ${short(r.url())} ${r.failure()?.errorText}`));
  page.on("console", (m) => add(`console ${m.type()} ${m.text().slice(0, 300)}`));
  page.on("pageerror", (e) => add(`pageerror ${String(e).slice(0, 300)}`));
  page.on("framenavigated", (f) => add(`nav ${short(f.url())}`));
  return { add, log };
}
const inPage = () => {
  const w = window as unknown as { __ev: string[] }; w.__ev = [];
  for (const type of ["mousedown", "mouseup", "click", "submit", "invalid", "touchend"]) window.addEventListener(type, (e) => {
    const n = e.target as HTMLElement; w.__ev.push(`${Math.round(performance.now())} ${type} ${n.nodeName} ${(n.textContent ?? "").slice(0, 40)}`);
    setTimeout(() => w.__ev.push(`   prevented=${e.defaultPrevented}`), 0);
  }, true);
};
async function dump(name: string, page: Page, r: { log: string[] }, err: unknown) {
  const state = await page.evaluate(() => ({ url: location.href, ready: document.readyState, y: scrollY, active: document.activeElement?.outerHTML.slice(0, 160), ev: (window as unknown as { __ev: string[] }).__ev, fields: [...document.querySelectorAll("main input, main select, main textarea")].map((x) => (x as HTMLInputElement).value) })).catch((e) => String(e));
  console.log(`DIAG-FAIL ${name}\n${String(err).slice(0, 300)}\n${JSON.stringify(state, null, 1)}\n${r.log.join("\n")}\nARIA\n${(await page.locator("main").ariaSnapshot().catch(String)).slice(0, 2500)}\nDIAG-END`);
}
test("shop click", async ({ page }) => {
  await page.addInitScript(inPage); const r = record(page);
  try {
    await page.goto("/shop", { waitUntil: "domcontentloaded" }); r.add("domcontentloaded");
    const link = page.getByRole("link", { name: /eSUN PLA\+/i }).first();
    await expect(link).toBeVisible({ timeout: 20_000 }); r.add("clicking"); await link.click(); r.add("clicked");
    await expect(page.getByRole("heading", { level: 1, name: /eSUN PLA\+/i })).toBeVisible();
  } catch (e) { await dump("shop", page, r, e); throw e; }
});
test("support send", async ({ page }) => {
  await useRole(page, "customer"); await page.addInitScript(inPage); const r = record(page);
  // Answered here, so that a hundred runs do not reach the limit for messages.
  await page.route("**/support/tickets/", (route) => route.request().method() === "POST"
    ? route.fulfill({ status: 201, json: { id: 1, ticket_number: "T-1", subject: "x", status: "open", category: "technical", messages: [] } }) : route.continue());
  try {
    await page.goto("/support"); r.add("loaded");
    await page.getByRole("combobox", { name: "Topic" }).selectOption("technical");
    await page.getByLabel("Subject").fill("DEMO printer jams");
    await page.getByLabel("What happened?").fill("DEMO: the extruder clicks after 10 minutes."); r.add("filled");
    const sent = page.waitForRequest((q) => q.method() === "POST" && q.url().endsWith("/support/tickets/"), { timeout: 15_000 });
    await Promise.all([sent, page.getByRole("button", { name: "Send to support" }).click({ timeout: 15_000 }).then(() => r.add("clicked"))]);
  } catch (e) { await dump("support", page, r, e); throw e; }
});
