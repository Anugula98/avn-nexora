import { expect, test } from "@playwright/test";

/**
 * /b2b is pre-rendered, so its form is visible before React attaches. A submit in that window
 * used to be a plain HTML form submission: the page reloaded and every field was lost.
 * The page's JavaScript is held back here to make that window wide and deterministic.
 * The answer is made up here, so nothing is created.
 */
test("an enquiry typed before the page is interactive is not lost", async ({ page }) => {
  await page.route("**/_next/static/chunks/**", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 4_000));
    await route.continue();
  });
  await page.route("**/b2b/enquiries/", (route) => route.fulfill({ status: 201, json: { id: "DEMO" } }));
  await page.goto("/b2b", { waitUntil: "commit" });

  const enquiry = page.waitForRequest((req) => req.method() === "POST" && req.url().includes("/b2b/enquiries/"), { timeout: 30_000 });
  await page.getByLabel("Company name").fill("DEMO Early Typist Pvt Ltd");
  await page.getByLabel("Contact name").fill("DEMO Asha");
  await page.getByLabel("Work email").fill("asha@demo.avnnexora.invalid");
  await page.getByRole("combobox", { name: "Quantity" }).selectOption({ index: 1 });
  await page.getByLabel("What do you need?").fill("DEMO clips");
  await page.getByRole("button", { name: "Send enquiry" }).click();

  expect((await enquiry).postDataJSON()).toMatchObject({ company_name: "DEMO Early Typist Pvt Ltd", contact_name: "DEMO Asha" });
  await expect(page).toHaveURL(/\/b2b$/);
});

test("an email filled in before the sign-in page is interactive is kept", async ({ page }) => {
  await page.route("**/_next/static/chunks/**", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 3_000));
    await route.continue();
  });
  await page.goto("/login", { waitUntil: "commit" });
  await page.getByLabel("Email").fill("early@demo.avnnexora.invalid");
  await page.getByLabel("Password", { exact: true }).fill("typed-early");
  await expect(page.getByRole("button", { name: "Sign in" })).toBeEnabled({ timeout: 30_000 });
  await expect(page.getByLabel("Email")).toHaveValue("early@demo.avnnexora.invalid");
  await expect(page.getByLabel("Password", { exact: true })).toHaveValue("typed-early");
});
