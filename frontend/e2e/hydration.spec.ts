import { expect, test } from "@playwright/test";

/**
 * /b2b is pre-rendered, so its form is visible before React attaches. A submit in that window
 * used to be a plain HTML form submission: the page reloaded and every field was lost.
 * The page's JavaScript is held back here to make that window wide and deterministic.
 * Runs as a guest, so the registration itself is refused and nothing is created.
 */
test("B2B registration typed before the page is interactive is not lost", async ({ page }) => {
  await page.route("**/_next/static/chunks/**", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 4_000));
    await route.continue();
  });
  await page.goto("/b2b", { waitUntil: "commit" });

  const registration = page.waitForRequest(
    (req) => req.method() === "POST" && req.url().includes("/b2b/organisations/register/"),
    { timeout: 30_000 },
  );
  await page.getByPlaceholder("Legal Company Name").fill("DEMO Early Typist Pvt Ltd");
  await page.getByPlaceholder(/15-char GSTIN/).fill("27AABCU9603R1ZM");
  await page.getByPlaceholder("Address Line 1").fill("1 DEMO Road");
  await page.getByPlaceholder("City").fill("Pune");
  await page.getByLabel("State").selectOption("Maharashtra");
  await page.getByPlaceholder("PIN Code").fill("411018");
  await page.getByRole("button", { name: /Register Organisation/ }).click();

  const req = await registration;
  expect(req.postDataJSON()).toMatchObject({ legal_name: "DEMO Early Typist Pvt Ltd", pin_code: "411018" });
  await expect(page).toHaveURL(/\/b2b$/);
});
