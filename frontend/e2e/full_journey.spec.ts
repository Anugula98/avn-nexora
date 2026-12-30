import { expect, test } from "@playwright/test";
import { demoBuyer } from "./support/helpers";
import { payWithTestCheckout } from "./support/shop";

for (const [label, width, height] of [["phone", 390, 844], ["desktop", 1440, 900]] as const) {
  test(`search, filter, colour, quantity and payment on a ${label}`, async ({ page }) => {
    test.setTimeout(120_000);
    const buyer = demoBuyer(`journey-${label}`);
    await page.setViewportSize({ width, height });

    // Search from the header, or from the menu on a phone.
    await page.goto("/shop");
    if (label === "phone") {
      await page.getByRole("button", { name: "Toggle navigation" }).click();
      await expect(page.getByRole("dialog", { name: "Menu" })).toBeVisible(); // the search is in it
    }
    await page.getByRole("searchbox", { name: "Search products" }).fill("PLA+");
    await page.getByRole("button", { name: "Submit search" }).click();
    await expect(page).toHaveURL(/\/search\?q=PLA/);

    // Filter: the form is in a drawer on a phone.
    if (label === "phone") await page.getByRole("button", { name: /^Filters/ }).click();
    await page.getByLabel(/^Price .*from$/).fill("1000");
    await page.getByRole("button", { name: "Apply filters" }).click();
    await expect(page).toHaveURL(/min_price=1000/);

    // Product and colour.
    await page.getByRole("link", { name: /eSUN PLA\+/i }).first().click();
    await expect(page.getByRole("heading", { level: 1, name: /eSUN PLA\+/i })).toBeVisible(); // the search results have colour buttons too
    await page.getByRole("button", { name: "Cyan", exact: true }).click();
    await expect(page.getByText("DEMO-FIL-CYN")).toBeVisible();
    await page.getByRole("button", { name: "Add to cart", exact: true }).first().click();
    await expect(page.getByRole("status").filter({ hasText: "Added" })).toBeVisible({ timeout: 20_000 });

    // Quantity: the total follows.
    await page.goto("/cart");
    await page.getByRole("group", { name: /Quantity for .*Cyan/ }).getByRole("button", { name: "Increase quantity" }).click();
    await expect(page.getByText("₹2,798").first()).toBeVisible();
    await page.getByRole("link", { name: /Proceed to Checkout/i }).click();

    await page.getByLabel("Email").fill(buyer.email);
    await page.getByLabel("Full name").fill(buyer.name);
    await page.getByLabel("Mobile number").fill(buyer.phone);
    await page.getByLabel("Flat, house number and street").fill(buyer.line1);
    await page.getByLabel("City").fill(buyer.city);
    await page.getByLabel("State").selectOption(buyer.state);
    await page.getByLabel("PIN code").fill(buyer.pin);
    await page.getByRole("button", { name: "Continue to review" }).click();
    await page.getByRole("checkbox", { name: /I am 18 or older/ }).check();
    await page.getByRole("button", { name: "Place order and pay" }).click();
    await expect(page.getByRole("heading", { name: /^Pay ₹/ })).toBeVisible({ timeout: 20_000 });
    await payWithTestCheckout(page);
  });
}
