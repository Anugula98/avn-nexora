import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { expect, type APIRequestContext, type Browser, type Page } from "@playwright/test";
import demo from "../fixtures/demo-users.json";

export type DemoUserKey = keyof typeof demo.users;
export const DEMO_PASSWORD = demo.password;
export const COURIER_TOKEN = "e2e-courier-token"; // matches config.settings.e2e

/**
 * Collects what the content security policy blocks (PROD-103). Call before the first page
 * load; every page of the tab reports to the test as soon as the browser notices.
 */
export async function watchSecurityPolicy(page: Page): Promise<string[]> {
  const reports: string[] = [];
  await page.exposeFunction("__reportCsp", (report: string) => reports.push(report));
  await page.addInitScript(() => {
    document.addEventListener("securitypolicyviolation", (event) => {
      const send = (window as unknown as { __reportCsp: (report: string) => void }).__reportCsp;
      send(`${event.effectiveDirective} ${event.blockedURI} (${location.pathname})`);
    });
  });
  return reports;
}

export function demoUser(key: DemoUserKey) {
  return demo.users[key];
}

/** RFC 6238 TOTP (SHA-1, 30 s, 6 digits), as pyotp computes it on the backend. */
export function totp(secret: string, at = Date.now()): string {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let bits = "";
  for (const ch of secret.replace(/=+$/, "").toUpperCase()) {
    bits += alphabet.indexOf(ch).toString(2).padStart(5, "0");
  }
  const key = Buffer.from(bits.match(/.{8}/g)!.map((b) => parseInt(b, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(at / 1000 / 30)));
  const mac = crypto.createHmac("sha1", key).update(counter).digest();
  const offset = mac[mac.length - 1] & 0xf;
  const code = (mac.readUInt32BE(offset) & 0x7fffffff) % 1_000_000;
  return code.toString().padStart(6, "0");
}

/** Sign in through the real login form, including the MFA code for staff roles that need it. */
export async function signInWithForm(page: Page, key: DemoUserKey): Promise<void> {
  const user = demoUser(key);
  await page.goto("/login");
  await page.getByLabel("Email").fill(user.email);
  await page.getByLabel("Password", { exact: true }).fill(DEMO_PASSWORD);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  if (user.mfa_secret) {
    await page.getByLabel("6-digit code").fill(totp(user.mfa_secret));
    await page.getByRole("button", { name: "Verify and sign in" }).click();
  }
  await page.waitForURL("**/account");
}

const AUTH_DIR = path.join(__dirname, "..", ".auth");

/** Reuses the session the setup project saved for `key` (see e2e/auth.setup.ts). */
export async function useRole(page: Page, key: DemoUserKey): Promise<void> {
  const state = JSON.parse(fs.readFileSync(path.join(AUTH_DIR, `${key}.json`), "utf-8"));
  await page.context().addCookies(state.cookies);
}

/** A separate browser window signed in as `key`, at desktop size (staff work at a desk). */
export async function rolePage(browser: Browser, key: DemoUserKey): Promise<Page> {
  const context = await browser.newContext({ storageState: path.join(AUTH_DIR, `${key}.json`) });
  return context.newPage();
}

/** Sign in over the API (one request), for specs where the login form is not under test. */
export async function signInWithApi(request: APIRequestContext, key: DemoUserKey): Promise<void> {
  const user = demoUser(key);
  await request.get("/api/v1/auth/csrf/");
  const csrf = (await request.storageState()).cookies.find((c) => c.name === "csrftoken")?.value ?? "";
  const res = await request.post("/api/v1/auth/login/", {
    headers: { "X-CSRFToken": csrf },
    data: { email: user.email, password: DEMO_PASSWORD, totp_code: user.mfa_secret ? totp(user.mfa_secret) : "" },
  });
  expect(res.status(), await res.text()).toBe(200);
}

/** Calls the staff API with the page's session cookies and CSRF token. */
export async function staffApi(page: Page, method: "POST" | "PATCH", path: string, data: unknown) {
  const csrf = (await page.context().cookies()).find((c) => c.name === "csrftoken")?.value ?? "";
  const res = await page.request.fetch(`/api/v1${path}`, { method, headers: { "X-CSRFToken": csrf }, data });
  expect(res.ok(), `${method} ${path}: ${res.status()} ${await res.text()}`).toBeTruthy();
  return res.json();
}

/** Staff finds an order in the order cockpit and ships it. Returns the courier's tracking number. */
export async function createShipment(staff: Page, orderNumber: string): Promise<string> {
  await staff.goto("/admin/orders");
  const rows = staff.getByRole("row");
  const row = rows.filter({ hasText: orderNumber });
  await expect(row).toBeVisible();
  await staff.getByPlaceholder(/Search order/i).fill(orderNumber);
  await staff.getByRole("button", { name: "Filter" }).click();
  // Wait for the heading row and this order alone: the row moves when the list arrives, and a click
  // made at that moment misses the button.
  await expect(rows).toHaveCount(2);
  const created = staff.waitForResponse((r) => r.url().includes("/admin/shipping/shipments/") && r.request().method() === "POST");
  await row.getByRole("button", { name: "Create Shipment" }).click();
  const { awb_number } = await (await created).json();
  expect(awb_number).toBeTruthy();
  return awb_number;
}

/** Plays the courier: a signed status webhook, as Shiprocket would send it. */
export async function courierUpdate(request: APIRequestContext, awb: string, currentStatus: string) {
  const res = await request.post("/api/v1/shipping/webhook/", {
    headers: { "X-Api-Key": COURIER_TOKEN },
    data: { awb, current_status: currentStatus, location: "Bengaluru Hub", event_id: `${awb}:${currentStatus}` },
  });
  expect(res.ok(), await res.text()).toBeTruthy();
}

/** Plays the payment gateway: a signed webhook, as Razorpay would send it. Returns the API's answer. */
export async function paymentWebhook(
  request: APIRequestContext,
  event: { id: string; type: string; orderId: string; paymentId: string },
): Promise<string> {
  const body = JSON.stringify({
    event: event.type,
    payload: { payment: { entity: { order_id: event.orderId, id: event.paymentId } } },
  });
  // The fake gateway's fixed secret (FakePaymentProvider in backend/integrations/payment.py).
  const signature = crypto.createHmac("sha256", "fake_test_secret").update(body).digest("hex");
  const res = await request.post("/api/v1/payments/webhook/", {
    headers: { "Content-Type": "application/json", "X-Razorpay-Signature": signature, "X-Razorpay-Event-Id": event.id },
    data: Buffer.from(body),
  });
  expect(res.ok(), await res.text()).toBeTruthy();
  return (await res.json()).status;
}

/** A unique, clearly fake address for one test run. */
export function demoBuyer(tag: string) {
  const id = `${tag}-${Date.now().toString(36)}`;
  return {
    email: `e2e-guest-${id}@demo.avnnexora.invalid`,
    name: `DEMO Buyer ${id}`,
    phone: "9876543210",
    line1: "10 DEMO Road",
    city: "Bengaluru",
    state: "Karnataka",
    pin: "560001",
  };
}

/**
 * Signs a printing URL token exactly as django.core.signing.dumps does, with the e2e stack's
 * fixed SECRET_KEY (config/settings/e2e.py), backdated by `ageSeconds`. Specs first prove a fresh
 * forged token is accepted, so a refused backdated one really is refused for being expired.
 */
export function printingToken(modelFileId: string, action: "download" | "upload", ageSeconds = 0): string {
  const SECRET_KEY = "e2e-only-secret-key-not-for-production";
  const SALT = "avn_nexora.printing.signed_url";
  const b64 = (buf: Buffer) => buf.toString("base64url");
  const b62 = (n: number) => {
    const digits = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";
    let out = "";
    do { out = digits[n % 62] + out; n = Math.floor(n / 62); } while (n > 0);
    return out;
  };
  const data = b64(Buffer.from(JSON.stringify({ model_file_id: modelFileId, action }), "latin1"));
  const value = `${data}:${b62(Math.floor(Date.now() / 1000) - ageSeconds)}`;
  const key = crypto.createHash("sha256").update(`${SALT}signer${SECRET_KEY}`).digest();
  return `${value}:${b64(crypto.createHmac("sha256", key).update(value).digest())}`;
}

/** One product in the cart of this browser, without going through the shop pages. */
export async function putSomethingInTheCart(page: Page): Promise<void> {
  await page.request.get("/api/v1/auth/csrf/");
  const { results } = await (await page.request.get("/api/v1/catalog/products/?in_stock=true")).json();
  const variant = results.flatMap((p: { variants: { id: number; available_quantity?: number }[] }) => p.variants)[0];
  await staffApi(page, "POST", "/cart/items/", { variant_id: variant.id, quantity: 1 });
}
