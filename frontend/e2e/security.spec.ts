import fs from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { demoBuyer, demoUser, printingToken, useRole, rolePage } from "./support/helpers";
import { guestCheckout, payWithTestCheckout } from "./support/shop";

const CUBE = fs.readFileSync(path.join(__dirname, "fixtures", "demo-cube.stl"));

async function csrf(page: Page) {
  return (await page.context().cookies()).find((c) => c.name === "csrftoken")!.value;
}

/** Uploads the demo cube through the same init → PUT → complete calls the configurator makes. */
async function uploadModel(page: Page): Promise<string> {
  const headers = { "X-CSRFToken": await csrf(page) };
  const init = await (await page.request.post("/api/v1/printing/uploads/init/", {
    headers, data: { original_name: "demo-cube.stl", size_bytes: CUBE.length, declared_mime_type: "model/stl" },
  })).json();
  expect((await page.request.put(init.upload_url, { data: CUBE, headers: { "Content-Type": "model/stl" } })).ok()).toBeTruthy();
  expect((await page.request.post(`/api/v1/printing/files/${init.file.id}/complete/`, { headers })).ok()).toBeTruthy();
  return init.file.id;
}

test.describe("a customer stays inside their own data", () => {
  let owner: { orderNumber: string; fileId: string; invoiceId: number };

  test.beforeAll(async ({ browser }) => {
    const page = await rolePage(browser, "customer");
    const buyer = { ...demoBuyer("security"), email: demoUser("customer").email };
    let orderNumber: string;
    try {
      ({ orderNumber } = await guestCheckout(page, buyer));
    } catch {
      // Another parallel Playwright project using the same demo customer can clear the shared cart mid-checkout.
      ({ orderNumber } = await guestCheckout(page, buyer));
    }
    await payWithTestCheckout(page);
    const fileId = await uploadModel(page);
    const invoices = async () => {
      const body = await (await page.request.get("/api/v1/invoices/")).json();
      return (body.results ?? body) as { id: number }[];
    };
    await expect.poll(async () => (await invoices()).length).toBeGreaterThan(0);
    owner = { orderNumber, fileId, invoiceId: (await invoices())[0].id };
  });

  test("the owner sees who sold the goods on their order and invoice", async ({ page }) => {
    await useRole(page, "customer");
    await page.goto("/orders");
    await page.getByRole("group", { name: `Order ${owner.orderNumber}` }).getByRole("link").click();
    await expect(page.getByText(/^Sold by .+ GSTIN \w{15}$/)).toBeVisible();

    await page.goto("/account/invoices");
    const invoice = page.getByRole("listitem").filter({ has: page.getByRole("button", { name: "Download invoice" }) }).first();
    await expect(invoice.getByText(/^Sold by /)).toBeVisible();
    await expect(invoice.getByText(/₹[\d,.]+/)).toBeVisible();
  });

  test("staff pages are refused to a customer", async ({ page }) => {
    await useRole(page, "customer2");
    for (const [route, title] of [
      ["/admin/orders", "Order Management Cockpit"],
      ["/admin/finance", "Finance Cockpit"],
      ["/admin/manufacturing", "Manufacturing Operator Console"],
      ["/admin/inventory", "Inventory Management Cockpit"],
    ]) {
      await page.goto(route);
      await expect(page.getByRole("heading", { name: title })).toBeVisible();
      await expect(page.getByRole("alert").filter({ hasText: /permission|access|not allowed/i })).toBeVisible();
    }
    expect((await page.request.get("/api/v1/admin/orders/")).status()).toBe(403);
  });

  test("another customer's order, invoice and file are refused", async ({ page }) => {
    await useRole(page, "customer2");
    expect([403, 404]).toContain((await page.request.get(`/api/v1/orders/${owner.orderNumber}/`)).status());
    expect([403, 404]).toContain((await page.request.get(`/api/v1/invoices/${owner.invoiceId}/download-link/`)).status());
    expect([403, 404]).toContain((await page.request.get(`/api/v1/printing/files/${owner.fileId}/download-url/`)).status());

    await page.goto(`/tracking?order=${owner.orderNumber}`);
    await page.getByRole("button", { name: "Track order" }).click();
    await expect(page.getByRole("alert").filter({ hasText: /./ })).toBeVisible();
    await expect(page.getByText(/^paid$/i)).toHaveCount(0);
  });

  test("a signed file URL works until it expires", async ({ page }) => {
    const url = (token: string) => `/api/v1/printing/files/${owner.fileId}/signed-download/?token=${encodeURIComponent(token)}`;
    const fresh = await page.request.get(url(printingToken(owner.fileId, "download")));
    expect(fresh.status(), "a correctly signed fresh token is accepted").toBe(200);

    const expired = await page.request.get(url(printingToken(owner.fileId, "download", 24 * 3600)));
    expect(expired.status()).toBe(403);
    expect(await expired.text()).toContain("expired");

    const tampered = await page.request.get(url(printingToken(owner.fileId, "download") + "x"));
    expect(tampered.status()).toBe(403);
  });
});
