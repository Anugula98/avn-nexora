import { expect, test, type Browser, type Page } from "@playwright/test";
import { courierUpdate, demoBuyer, demoUser, staffApi, totp, DEMO_PASSWORD, rolePage as staffPage, useRole } from "../support/helpers";
import { guestCheckout, payWithTestCheckout } from "../support/shop";

async function shipAndDeliver(browser: Browser, request: Page["request"], orderNumber: string) {
  const staff = await staffPage(browser, "orders");
  await staff.goto("/admin/orders");
  await staff.getByPlaceholder(/Search order/i).fill(orderNumber);
  await staff.getByRole("button", { name: "Filter" }).click();
  const created = staff.waitForResponse((r) => r.url().includes("/admin/shipping/shipments/") && r.request().method() === "POST");
  await staff.getByRole("row").filter({ hasText: orderNumber }).getByRole("button", { name: "Create Shipment" }).click();
  const { awb_number } = await (await created).json();
  await courierUpdate(request, awb_number, "Delivered");
  return staff;
}

/** Opens an order from the list, as a customer does. */
async function openOrder(page: Page, orderNumber: string) {
  await page.goto("/orders");
  await page.getByRole("group", { name: `Order ${orderNumber}` }).getByRole("link").click();
  await expect(page.getByRole("heading", { level: 1, name: `Order ${orderNumber}` })).toBeVisible();
  return page.getByRole("main");
}

test("failed payment, then a successful retry", async ({ page }) => {
  await guestCheckout(page, demoBuyer("retry"));
  await page.getByRole("button", { name: "Simulate failed payment" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Payment failed. You have not been charged." })).toBeVisible();
  await payWithTestCheckout(page);
});

test("coupon created by marketing is applied at checkout", async ({ page, browser }) => {
  const code = `E2E${Date.now().toString(36).toUpperCase()}`;
  const marketing = await staffPage(browser, "marketing");
  await marketing.goto("/admin/marketing");
  await marketing.getByLabel("Code").fill(code);
  await marketing.getByLabel("Type").selectOption("percentage");
  await marketing.getByLabel("Value").fill("10.00");
  await marketing.getByLabel(/Min Cart/).fill("0.00");
  await marketing.getByRole("button", { name: "Create Coupon" }).click();
  await expect(marketing.getByRole("cell", { name: code })).toBeVisible();

  const { totals } = await guestCheckout(page, demoBuyer("coupon"), code);
  expect(totals.subtotal).toBeGreaterThan(0);
  expect(totals.discount).toBeCloseTo(totals.subtotal * 0.1, 2);
  await payWithTestCheckout(page);
});

test("customer cancels before shipment", async ({ page }) => {
  await useRole(page, "customer");
  const buyer = { ...demoBuyer("cancel"), email: demoUser("customer").email };
  const { orderNumber } = await guestCheckout(page, buyer);
  await payWithTestCheckout(page);

  const order = await openOrder(page, orderNumber);
  await order.getByRole("button", { name: "Cancel Order" }).click();
  await page.getByRole("dialog", { name: "Cancel this order?" }).getByRole("button", { name: "Yes, cancel it" }).click();
  await expect(order.getByRole("status")).toContainText(`Order ${orderNumber} is cancelled.`);
  await expect(order.getByRole("list", { name: "Order progress" }).getByText("Cancelled")).toBeVisible();
  await expect(order.getByRole("button", { name: "Cancel Order" })).toHaveCount(0);
});

test("return with a partial refund and a credit note", async ({ page, browser, request }) => {
  await useRole(page, "customer2");
  const buyer = { ...demoBuyer("return"), email: demoUser("customer2").email };
  const { orderNumber } = await guestCheckout(page, buyer, "", /Textured PEI/i);
  await payWithTestCheckout(page);
  await shipAndDeliver(browser, request, orderNumber);

  const card = await openOrder(page, orderNumber);
  await expect(card.getByText(/Tracking number/)).toBeVisible();
  await card.getByText("Request a return").click();
  await card.getByRole("spinbutton").first().fill("1");
  await card.getByLabel("Reason").fill("DEMO: wrong colour");
  const createdReturn = page.waitForResponse((r) => r.url().endsWith("/returns/") && r.request().method() === "POST");
  await card.getByLabel(/Photos of the problem/).setInputFiles("e2e/fixtures/demo-preview.png");
  const savedPhoto = page.waitForResponse((r) => r.url().endsWith("/photos/") && r.request().method() === "POST");
  await card.getByRole("button", { name: "Submit return request" }).click();
  const { id: returnId } = await (await createdReturn).json();
  const photo = await (await savedPhoto).json();
  await expect(card.getByRole("status")).toHaveText(`Return request #${returnId} was submitted for review.`);

  // The photo is private: its link works for the owner and is useless to anyone else.
  const link = await (await page.request.get(`/api/v1/returns/photos/${photo.id}/download-link/`)).json();
  const opened = await page.request.get(link.download_url);
  expect(opened.status()).toBe(200);
  expect(opened.headers()["content-type"]).toBe("image/png");
  expect([401, 403]).toContain((await request.get(link.download_url)).status());

  // No staff screen exists for returns (recorded in docs/F3_REPORT.md), so staff act through the
  // same API the cockpit would call, with their own signed-in sessions.
  const orders = await staffPage(browser, "orders");
  await staffApi(orders, "POST", `/admin/returns/${returnId}/approve/`, {});
  const finance = await staffPage(browser, "finance");
  const before = await (await finance.request.get("/api/v1/admin/invoices/gst-summary/")).json();
  await staffApi(finance, "POST", `/admin/returns/${returnId}/inspect/`, {
    decision: "partial_refund", refund_amount_inr: "100.00", restock_approved: true, notes: "DEMO partial",
  });
  const after = await (await finance.request.get("/api/v1/admin/invoices/gst-summary/")).json();
  expect(Number(after.credit_note_count)).toBe(Number(before.credit_note_count) + 1);

  await page.goto("/account/returns");
  // The demo customer keeps earlier runs' returns, so look inside this return's row only.
  const row = page.getByRole("listitem").filter({ has: page.getByText(`Return #${returnId}`, { exact: true }) });
  await expect(row).toBeVisible();
  await expect(row.getByText("Refund ₹100")).toBeVisible();
});

test("staff sign-in requires the authenticator code", async ({ page }) => {
  const staff = demoUser("finance");
  await page.goto("/login");
  await page.getByLabel("Email").fill(staff.email);
  await page.getByLabel("Password").fill(DEMO_PASSWORD);
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await expect(page.getByRole("alert").filter({ hasText: /TOTP MFA code is required/i })).toBeVisible();

  // Each code works once, and the setup may have just used the current one: use the next.
  await page.getByLabel(/Authenticator Code/i).fill(totp(staff.mfa_secret, Date.now() + 30_000));
  await page.getByRole("button", { name: /^Sign In$/i }).click();
  await page.waitForURL("**/account");
  await page.goto("/admin/finance");
  await expect(page.getByRole("heading", { name: "Finance Cockpit" })).toBeVisible();
  await expect(page.getByText("Net Invoiced")).toBeVisible();
});
