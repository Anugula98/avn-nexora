import { expect, test, type Locator, type Page } from "@playwright/test";
import { demoBuyer } from "./support/helpers";

/** Presses Tab until `target` has the focus, as a customer without a mouse does, and checks that it can be seen. */
async function tabTo(page: Page, target: Locator) {
  await expect(target).toBeEnabled();
  const focused = () => target.evaluate((element) => element === document.activeElement);
  for (let step = 0; step < 150 && !(await focused()); step += 1) await page.keyboard.press("Tab");
  await expect(target).toBeFocused();
  await expect(target).toBeInViewport();
}

async function press(page: Page, target: Locator) {
  await tabTo(page, target);
  await page.keyboard.press("Enter");
}

async function type(page: Page, label: string, text: string) {
  const box = page.getByLabel(label, { exact: true });
  await tabTo(page, box);
  await page.keyboard.type(text);
  await expect(box).toHaveValue(text);
}

test("a guest buys with the keyboard alone (PROD-014)", async ({ page }) => {
  test.slow(); // every step is a key press
  const buyer = demoBuyer("keyboard");
  await page.goto("/shop");
  await press(page, page.locator("h3").getByRole("link", { name: /eSUN PLA\+/i }).first());
  await expect(page.getByRole("heading", { level: 1, name: /eSUN PLA\+/i })).toBeVisible();

  const add = page.getByRole("button", { name: "Add to cart", exact: true }).first();
  await press(page, add);
  await expect(page.getByRole("status").filter({ hasText: /Added .*eSUN PLA\+.* to the cart/i })).toBeVisible();
  await expect(add).toBeFocused(); // the focus must not get lost while the button works
  await press(page, page.getByRole("link", { name: "View cart" }).first());
  await press(page, page.getByRole("link", { name: /Proceed to Checkout/i }));

  await type(page, "Email", buyer.email);
  await type(page, "Mobile number", buyer.phone);
  await type(page, "Full name", buyer.name);
  await type(page, "Flat, house number and street", buyer.line1);
  await type(page, "PIN code", buyer.pin);
  await type(page, "City", buyer.city);
  const state = page.getByLabel("State");
  await tabTo(page, state);
  await page.keyboard.type(buyer.state);
  await expect(state.locator("option:checked")).toHaveText(buyer.state);
  await press(page, page.getByRole("button", { name: "Continue to review" }));
  await tabTo(page, page.getByRole("checkbox", { name: /I am 18 or older/ }));
  await page.keyboard.press("Space");
  await press(page, page.getByRole("button", { name: "Place order and pay" }));
  await expect(page.getByRole("heading", { name: /^Pay ₹/ })).toBeVisible();
  await press(page, page.getByRole("button", { name: "Simulate successful payment" }));
  await expect(page.getByRole("heading", { name: /Your order is paid/ })).toBeVisible();
});
