// What a customer sees while one part of the shop is down, and whether their order survives.
//
//   python scripts/ops/drill_stack.py up --dir <dir> --dump <demo backup> --build
//   DRILL_DIR=<dir> E2E_PYTHON=<python> node e2e/ops/outage_drill.mjs <report.json> [postgres redis payment worker]
//
// For each part: an order is taken to the payment step, the part is stopped, the customer browses,
// adds to the cart, pays and starts a second checkout, /readyz and /metrics are read, the part is
// started again, and the order is checked. Demo data and fake providers only.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
const [reportFile, ...only] = process.argv.slice(2);
const parts = only.length ? only : ["postgres", "redis", "payment", "worker"];
const dir = process.env.DRILL_DIR;
const python = process.env.E2E_PYTHON ?? "python";
const shots = path.join(dir, "shots");
fs.mkdirSync(shots, { recursive: true });
const web = "http://localhost:3000";

const stack = (...args) =>
  execFileSync(python, [path.join(root, "scripts/ops/drill_stack.py"), "--dir", dir, ...args], { encoding: "utf8" });
const health = () => ({ ready: JSON.parse(stack("status"))["/readyz"], metrics: JSON.parse(stack("metrics")) });
/** The figures the alert rules watch (infrastructure/observability/prometheus-alerts.yml). */
const signals = (m) => {
  if (m.status !== 200) return { metrics_status: m.status, would_alert: ["BackendReadinessDown"] };
  const value = (name) => Number(m.body.match(new RegExp(`^${name.replace(/[{}"]/g, "\\$&")} (\\S+)$`, "m"))?.[1] ?? NaN);
  return {
    broker_up: value("avn_celery_broker_up"), queue: value('avn_celery_queue_depth{queue="celery"}'),
    server_errors: value("avn_http_server_errors_total"), payment_provider_errors: value("avn_payment_provider_errors_total"),
    oldest_waiting_event_seconds: value("avn_domain_event_oldest_waiting_seconds"),
  };
};
const sleep = (s) => new Promise((r) => setTimeout(r, s * 1000));

function orderState(number) {
  const code = `
import json
from orders.models import Order
from payments.models import Payment, PaymentEvent
from invoices.models import Invoice
o = Order.objects.filter(order_number=${JSON.stringify(number)}).first()
print("STATE=" + json.dumps(o and {"order": o.status, "payment": [p.status for p in Payment.objects.filter(order_id=o.pk)], "invoices": Invoice.objects.filter(order_id=o.pk).count()}))`;
  const env = {
    ...process.env, DJANGO_SETTINGS_MODULE: "drill_settings", PYTHONPATH: path.join(root, "scripts/ops"),
    POSTGRES_HOST: "127.0.0.1", POSTGRES_PORT: "55432", POSTGRES_USER: "postgres", POSTGRES_PASSWORD: "unused",
    POSTGRES_DB: "avn_nexora_drill", E2E_REDIS_URL: "redis://127.0.0.1:56390/0",
  };
  const out = execFileSync(python, ["manage.py", "shell", "-c", code], { cwd: path.join(root, "backend"), env, encoding: "utf8" });
  return JSON.parse(out.split("\n").find((l) => l.startsWith("STATE=")).slice(6));
}

async function addToCart(page) {
  await page.goto(`${web}/shop`, { waitUntil: "domcontentloaded" });
  await page.getByRole("link", { name: /eSUN PLA\+/i }).first().click({ timeout: 20_000 });
  await page.getByRole("button", { name: "Add to cart", exact: true }).click({ timeout: 20_000 });
}

async function checkout(page) {
  await page.goto(`${web}/checkout`);
  for (const [label, value] of [["Email", "drill@example.com"], ["Full name", "DEMO Drill"], ["Mobile number", "9876543210"], ["City", "Bengaluru"], ["PIN code", "560001"]])
    await page.getByLabel(label).fill(value, { timeout: 20_000 });
  await page.getByLabel("State").selectOption("Karnataka");
  await page.getByLabel("Flat, house number and street").fill("10 DEMO Road");
  await page.getByRole("button", { name: "Continue to review" }).click();
  await page.getByRole("checkbox", { name: /I am 18 or older/ }).check({ timeout: 40_000 });
  await page.getByRole("button", { name: "Place order and pay" }).click();
  await page.getByRole("heading", { name: /^Pay ₹/ }).waitFor({ timeout: 60_000 });
  return (await page.locator("span.font-mono").first().textContent()).trim();
}

const report = { started: new Date().toISOString(), drills: {} };
const browser = await chromium.launch();

for (const part of parts) {
  console.log(`== ${part}`);
  const seen = {};
  const errors = [];
  const customer = await browser.newPage();
  const visitor = await browser.newPage();
  for (const p of [customer, visitor])
    p.on("response", (r) => { if (r.status() >= 500) errors.push(`${r.status()} ${new URL(r.url()).pathname}`); });

  /** Run a step, and record how long it took and what the page then says. */
  async function look(name, page, act) {
    const began = Date.now();
    let outcome = "done";
    try {
      await act();
    } catch (e) {
      outcome = `stopped: ${String(e.message).split("\n")[0].slice(0, 140)}`;
    }
    await sleep(1);
    const says = await page.locator('main [role="alert"], main [role="status"], main h1, main h2').allInnerTexts().catch(() => []);
    seen[name] = { outcome, seconds: Math.round((Date.now() - began) / 100) / 10, says: [...new Set(says.map((t) => t.trim()).filter(Boolean))].slice(0, 8) };
    await page.screenshot({ path: path.join(shots, `${part}-${name}.png`) }).catch(() => {});
    console.log(name, JSON.stringify(seen[name]));
  }

  await addToCart(customer);
  await customer.getByRole("status").filter({ hasText: "Added" }).waitFor();
  const order = await checkout(customer);
  const before = orderState(order);

  const healthy = signals(health().metrics);
  const stopped = Date.now();
  stack("stop", part);
  await look("home", visitor, async () => { const r = await visitor.goto(web, { timeout: 60_000 }); if (r.status() >= 400) throw new Error(`HTTP ${r.status()}`); });
  await look("shop", visitor, async () => { const r = await visitor.goto(`${web}/shop`, { timeout: 60_000 }); if (r.status() >= 400) throw new Error(`HTTP ${r.status()}`); });
  await look("add_to_cart", visitor, async () => { await addToCart(visitor); await visitor.getByRole("status").filter({ hasText: "Added" }).waitFor({ timeout: 30_000 }); });
  await look("new_checkout", visitor, async () => { seen.new_order = await checkout(visitor); });
  const pay = customer.getByRole("button", { name: "Simulate successful payment" });
  await look("pay", customer, async () => {
    if (!(await pay.isVisible())) throw new Error("no payment button");
    await pay.click();
    await customer.getByRole("heading", { name: /Your order is paid/ }).waitFor({ timeout: 40_000 });
  });
  const during = health();
  stack("start", part);
  const outage = Math.round((Date.now() - stopped) / 1000);

  // Back: the customer presses the button again if the payment did not go through.
  let retried = null;
  if (seen.pay.outcome !== "done") {
    await look("pay_again_after_recovery", customer, async () => {
      await sleep(3);
      await pay.click({ timeout: 15_000 });
      await customer.getByRole("heading", { name: /Your order is paid/ }).waitFor({ timeout: 40_000 });
    });
    retried = seen.pay_again_after_recovery.outcome;
  }
  let after;
  const waitedFrom = Date.now();
  const limit = Number(process.env.DRILL_WAIT ?? 60);
  do { await sleep(5); after = orderState(order); } while (!(after?.order === "paid" && after.invoices) && Date.now() - waitedFrom < limit * 1000);
  report.drills[part] = {
    outage_seconds: outage, customer_sees: seen, server_errors: [...new Set(errors)],
    readyz: during.ready, metrics_seconds: during.metrics.seconds, metrics_before: healthy, metrics_during: signals(during.metrics), order_before: before, paid_after_retry: retried, order_after: after,
    order_safe: after?.order === "paid" && after.invoices === 1,
  };
  console.log("errors", errors.length, [...new Set(errors)].join(", "));
  console.log("readyz", during.ready.status, during.ready.seconds, during.ready.body.slice(0, 160), "| metrics", during.metrics.seconds, JSON.stringify(healthy), JSON.stringify(signals(during.metrics)));
  console.log("after", JSON.stringify(after));
  await customer.close();
  await visitor.close();
}
await browser.close();
report.finished = new Date().toISOString();
fs.writeFileSync(reportFile, JSON.stringify(report, null, 2));
