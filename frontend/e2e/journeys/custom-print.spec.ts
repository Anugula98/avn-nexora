import path from "node:path";
import { expect, test } from "@playwright/test";
import { courierUpdate, rolePage as staffPage, useRole, watchSecurityPolicy } from "../support/helpers";
import { payWithTestCheckout } from "../support/shop";

const CUBE = path.join(__dirname, "..", "fixtures", "demo-cube.stl");

test("upload → preview → configure → quote → accept → pay → job → QC → ship", async ({ page, browser, request }) => {
  test.setTimeout(120_000);
  const policyReports = await watchSecurityPolicy(page);
  await useRole(page, "customer");

  // Upload and preview.
  await page.goto("/custom-print");
  await page.locator("#model-file-input").setInputFiles(CUBE);
  await expect(page.getByText(/Analysis: (ok|warning)/i)).toBeVisible({ timeout: 30_000 });
  // The viewer needs WebGL. Browsers without it (headless Firefox on CI's GPU-less Linux runners)
  // must get the labelled fallback with the model's dimensions instead: assert whichever applies.
  const webgl = await page.evaluate(() => {
    // Same test as isWebGLAvailable() in src/lib/webgl.ts.
    const canvas = document.createElement("canvas");
    return Boolean(
      window.WebGLRenderingContext && (canvas.getContext("webgl") || canvas.getContext("experimental-webgl")),
    );
  });
  if (webgl) {
    await expect(page.locator("canvas").first()).toBeVisible({ timeout: 30_000 });
    // The size under the model follows the scale slider.
    const size = page.locator("dd").filter({ hasText: /^[\d.]+ × [\d.]+ × [\d.]+ mm$/ });
    await page.getByText("Change the size").click();
    const original = (await size.textContent())!;
    await page.getByLabel("Scale slider (percent)").fill("200");
    await expect(size).not.toHaveText(original);
    await page.getByLabel("Scale slider (percent)").fill("100");
    await expect(size).toHaveText(original);
    await page.getByText("More ways to look at it").click();
    await page.getByRole("button", { name: "Overhangs" }).click();
    await expect(page.getByText(/usually need supports/)).toBeVisible();
  } else {
    const fallback = page.getByRole("region", { name: "3D model preview fallback" });
    await expect(fallback).toContainText("3D preview unavailable");
    await expect(fallback).toContainText(/Scaled dimensions: [\d.]+ × [\d.]+ × [\d.]+ mm/);
  }

  // Configure and request a quote.
  const quantity = page.getByRole("textbox", { name: "Quantity" });
  await quantity.fill("2");
  await quantity.press("Tab");
  await page.getByRole("checkbox", { name: /I am 18 or older/ }).check();
  await page.getByRole("button", { name: "Request a quotation" }).click();
  const quoteNumber = (await page.getByText(/requested\. We will check your model/).locator("strong").textContent())!.trim();
  await page.getByRole("link", { name: "See your quotation" }).click();
  await page.waitForURL(/\/quotes\/[0-9a-f-]{36}$/);
  const quoteId = page.url().split("/").pop();

  // The quotation manager prices it.
  const quotes = await staffPage(browser, "quotes");
  await quotes.goto("/admin/quotations");
  const card = quotes.getByRole("group", { name: `Quote ${quoteNumber}` });
  await card.getByLabel("Final Subtotal (INR)").fill("750.00");
  await card.getByLabel("Staff Notes").fill("DEMO price");
  await card.getByRole("button", { name: "Send Quote" }).click();
  await expect(card.getByText("quoted", { exact: true })).toBeVisible();

  // The customer accepts and pays.
  await page.reload();
  await page.getByRole("button", { name: "Accept Quote" }).click();
  await page.getByLabel("Recipient Name").fill("DEMO Maker Customer");
  await page.getByLabel("Phone").fill("9876543210");
  await page.getByLabel("Address", { exact: true }).fill("10 DEMO Road");
  await page.getByLabel("City").fill("Bengaluru");
  await page.getByLabel("State").selectOption("Karnataka");
  await page.getByLabel("PIN Code").fill("560001");
  await page.getByRole("button", { name: /Continue to payment/ }).click();
  await payWithTestCheckout(page);

  // The paid quote becomes a print job; the operator runs it through QC and ships it.
  const maker = await staffPage(browser, "maker");
  const jobs = await (await maker.request.get("/api/v1/manufacturing/jobs/")).json();
  const job = (jobs.results ?? jobs).find((j: { quote_id: string }) => j.quote_id === quoteId);
  expect(job, "a print job exists for the paid quote").toBeTruthy();
  expect(Number(job.estimated_grams), "the quote's automatic estimate reaches the job").toBeGreaterThan(0);

  await maker.goto("/admin/manufacturing");
  const jobCard = maker.getByRole("group", { name: `Job ${job.job_number}` });
  const printerSelect = jobCard.getByLabel(`Assign printer for ${job.job_number}`);
  let chosenPrinter = "";
  await expect(async () => {
    const options = await printerSelect.locator("option").all();
    for (const opt of options) {
      const text = (await opt.textContent()) ?? "";
      if (text.endsWith("(available)")) {
        chosenPrinter = (await opt.getAttribute("value")) ?? "";
        break;
      }
    }
    expect(chosenPrinter).not.toBe("");
  }).toPass({ timeout: 30_000 });
  await printerSelect.selectOption(chosenPrinter);
  await jobCard.getByRole("button", { name: "Start" }).click();
  await jobCard.getByLabel(`Actual grams for ${job.job_number}`).fill("14.5");
  await jobCard.getByLabel(`Actual hours for ${job.job_number}`).fill("1.5");
  await jobCard.getByRole("button", { name: "Complete" }).click();
  await jobCard.getByRole("button", { name: "QC Pass" }).click();
  await jobCard.getByRole("button", { name: "Pack Job" }).click();
  await jobCard.getByRole("button", { name: "Ship Order" }).click();
  const shipped = maker.getByText(/Shipment created: AWB (\S+)/);
  await expect(shipped).toBeVisible();
  const awb = (await shipped.textContent())!.split("AWB ")[1].trim();

  await courierUpdate(request, awb, "Delivered");
  await page.goto("/orders");
  await expect(page.getByRole("group", { name: /^Order / }).filter({ hasText: "delivered" }).first()).toBeVisible();
  expect(policyReports, "the content security policy would block nothing").toEqual([]);
});

test("a file that is not a 3D model is rejected with a clear message", async ({ page }) => {
  await useRole(page, "customer2");
  await page.goto("/custom-print");
  await page.locator("#model-file-input").setInputFiles(path.join(__dirname, "..", "fixtures", "not-a-model.stl"));
  await expect(page.getByRole("alert").filter({ hasText: /./ }).first()).toBeVisible({ timeout: 30_000 });
  const message = (await page.getByRole("alert").filter({ hasText: /./ }).first().textContent())!;
  expect(message.length, `clear message, got: ${message}`).toBeGreaterThan(15);
  console.log(`rejected-file message: ${message}`);
});

// Launch gate L-62. The largest file we accept (L-51) is above Django's 2.5 MB for a body read into
// memory, and must not go through the shop's server, which holds what it passes on in memory.
test("a 10 MB model arrives, sent straight to the API", async ({ page }) => {
  test.setTimeout(120_000);
  const policyReports = await watchSecurityPolicy(page);
  await useRole(page, "customer2");
  // STEP: staff check these by hand, so this file does not keep the worker from the other journeys.
  const model = Buffer.alloc(10 * 1024 * 1024, " ");
  model.write("ISO-10303-21;\n");

  await page.goto("/custom-print");
  const sent = page.waitForResponse((r) => r.url().includes("/direct-upload/") && r.request().method() === "PUT");
  const checked = page.waitForResponse((r) => r.url().endsWith("/complete/"), { timeout: 90_000 });
  await page.locator("#model-file-input").setInputFiles({ name: "large.step", mimeType: "model/step", buffer: model });

  const upload = await sent;
  expect(upload.status()).toBe(200);
  expect(new URL(upload.url()).origin, "past the shop's server").not.toBe(new URL(page.url()).origin);
  const completed = await checked;
  expect(completed.status()).toBe(200);
  expect((await completed.json()).size_bytes).toBe(model.length);
  expect(policyReports, "the content security policy would block nothing").toEqual([]);
});
