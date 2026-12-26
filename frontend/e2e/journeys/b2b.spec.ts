import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import { staffApi, useRole, rolePage } from "../support/helpers";

// RFQs, purchase orders and invoices have no screens yet (recorded in docs/F3_REPORT.md), so after
// registering in the B2B portal each party acts through the API with its own signed-in session.


async function api(page: Page, method: "GET" | "POST", path: string, data?: unknown) {
  if (method === "GET") {
    const res = await page.request.get(`/api/v1${path}`);
    expect(res.ok(), `${path}: ${res.status()} ${await res.text()}`).toBeTruthy();
    return res.json();
  }
  return staffApi(page, "POST", path, data ?? {});
}

async function myOrg(request: APIRequestContext) {
  const res = await request.get("/api/v1/b2b/organisations/me/");
  return res.ok() ? (await res.json()).organisation : null;
}

test("B2B: register → RFQ → quote → PO → approval → order → invoice", async ({ page, browser }) => {
  test.setTimeout(120_000);
  await useRole(page, "b2b");
  const buyer = page;

  if (!(await myOrg(buyer.request))) {
    await buyer.goto("/b2b#register-business");
    await buyer.getByLabel("Legal company name").fill("DEMO Robotics Pvt Ltd");
    await buyer.getByLabel("GSTIN").fill("27AABCU9603R1ZM");
    await buyer.getByLabel("Address", { exact: true }).fill("Plot 42, DEMO MIDC");
    await buyer.getByLabel("City").fill("Pune");
    await buyer.getByLabel("State").selectOption("Maharashtra");
    await buyer.getByLabel("PIN Code").fill("411018");
    await buyer.getByRole("button", { name: "Register business" }).click();
    await expect(buyer.getByRole("heading", { name: "DEMO Robotics Pvt Ltd" })).toBeVisible();
  }
  const org = await myOrg(buyer.request);

  const staff = await rolePage(browser, "orders");
  await api(staff, "POST", `/b2b/admin/organisations/${org.id}/verify/`, { status: "verified" });
  await api(staff, "POST", `/b2b/admin/organisations/${org.id}/credit-terms/`, { credit_terms_enabled: true });

  const approver = await rolePage(browser, "b2bapprover");
  const approverId = (await api(approver, "GET", "/auth/me/")).user.id;
  // Staff add members: a company admin who could do it was able to read any customer's orders.
  await api(staff, "POST", `/b2b/organisations/${org.id}/members/`, { user_id: approverId, role: "approver" });

  const products = await (await buyer.request.get("/api/v1/catalog/products/")).json();
  const variant = products.results.find((p: { variants: unknown[] }) => p.variants.length).variants[0];
  const rfq = await api(buyer, "POST", `/b2b/organisations/${org.id}/rfqs/`, {
    title: `DEMO batch ${Date.now()}`, notes: "DEMO", lines: [{ variant_id: variant.id, description: "DEMO line", quantity: 20 }],
  });
  await api(staff, "POST", `/b2b/admin/rfqs/${rfq.id}/quote/`, {
    line_quotes: [{ line_id: rfq.lines[0].id, quoted_unit_price_inr: "1250.00" }], notes: "DEMO quote",
  });
  await api(buyer, "POST", `/b2b/organisations/${org.id}/rfqs/${rfq.id}/respond/`, { accept: true });

  const po = await api(buyer, "POST", `/b2b/organisations/${org.id}/purchase-orders/`, {
    po_number: `PO-DEMO-${Date.now()}`, payment_terms: "net_30", rfq_id: rfq.id,
  });
  expect(Number(po.total_inr)).toBe(25000);
  await api(approver, "POST", `/b2b/organisations/${org.id}/purchase-orders/${po.id}/approve/`, { approve: true });
  // The courier needs a phone number (PROD-082); converting also takes the stock (PROD-048).
  const converted = await api(approver, "POST", `/b2b/organisations/${org.id}/purchase-orders/${po.id}/convert/`, {
    shipping_address: { phone: "9876543210" },
  });
  const invoice = await api(buyer, "POST", `/b2b/organisations/${org.id}/orders/${converted.order_id}/invoice/`, {});
  expect(JSON.stringify(invoice)).toMatch(/INV|invoice/i);

  const statement = await api(buyer, "GET", `/b2b/organisations/${org.id}/statement/`);
  expect(JSON.stringify(statement)).toContain(String(converted.order_number ?? converted.order_id));
});
