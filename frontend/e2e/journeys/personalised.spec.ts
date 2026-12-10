import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { useRole, rolePage } from "../support/helpers";

const PREVIEW = fs.readFileSync(path.join(__dirname, "..", "fixtures", "demo-preview.png"));

test("personalised order with a revision, then design approval", async ({ page, browser }) => {
  test.setTimeout(90_000);
  await useRole(page, "customer2");
  await page.goto("/personalised");
  await page.getByLabel("Product Type").selectOption("keychains");
  await page.getByLabel("Text", { exact: true }).fill("DEMO NEXORA");
  await page.locator("#custom-text").fill("DEMO: blue keychain, bold font");
  const created = page.waitForResponse((r) => r.url().endsWith("/printing/personalised/orders/") && r.request().method() === "POST");
  await page.getByRole("button", { name: "Submit Personalised Order" }).click();
  const order = await (await created).json();
  const card = page.getByRole("group", { name: `Personalised order ${order.order_number}` });
  await expect(card).toBeVisible();

  // No staff screen exists for previews (recorded in docs/F3_REPORT.md): the quotation manager
  // uploads through the API with their own signed-in session.
  const staff = await rolePage(browser, "quotes");
  const csrf = (await staff.context().cookies()).find((c) => c.name === "csrftoken")!.value;
  const uploadPreview = async (notes: string) => {
    const res = await staff.request.post(`/api/v1/printing/admin/personalised/orders/${order.id}/preview/`, {
      headers: { "X-CSRFToken": csrf },
      multipart: { file: { name: "preview.png", mimeType: "image/png", buffer: PREVIEW }, notes },
    });
    expect(res.ok(), await res.text()).toBeTruthy();
  };

  await uploadPreview("DEMO preview v1");
  await page.reload();
  await card.getByLabel("Revision instructions").fill("DEMO: make the text larger");
  await card.getByRole("button", { name: "Request Revision" }).click();
  await expect(card.getByText("revision_requested")).toBeVisible();

  await uploadPreview("DEMO preview v2");
  await page.reload();
  await card.getByRole("button", { name: "Approve Design" }).click();
  await expect(card.getByText("approved")).toBeVisible();

  const started = await staff.request.post(`/api/v1/printing/admin/personalised/orders/${order.id}/start-production/`, {
    headers: { "X-CSRFToken": csrf },
  });
  expect(started.ok(), await started.text()).toBeTruthy();
  await page.reload();
  await expect(card.getByText(/in_production|production/)).toBeVisible();
});
