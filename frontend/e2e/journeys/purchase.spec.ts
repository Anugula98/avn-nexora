import { expect, test } from "@playwright/test";
import { courierUpdate, createShipment, demoBuyer, paymentWebhook, rolePage, watchSecurityPolicy } from "../support/helpers";
import { guestCheckout, payWithTestCheckout, trackAsGuest } from "../support/shop";

test("guest browse → cart → checkout → pay → shipped → delivered", async ({ page, browser, request }) => {
  const policyReports = await watchSecurityPolicy(page);
  const buyer = demoBuyer("purchase");
  const order = await guestCheckout(page, buyer);
  const paid = await payWithTestCheckout(page);

  // The gateway also reports the payment, and sends the same event again.
  const event = {
    id: `evt_${order.orderNumber}`, type: "payment.captured",
    orderId: paid.provider_order_id, paymentId: paid.provider_payment_id,
  };
  expect(await paymentWebhook(request, event)).toBe("accepted");
  // A repeat is accepted again until the worker has processed the first one, then ignored.
  await expect.poll(() => paymentWebhook(request, event), { timeout: 30_000 }).toBe("duplicate_ignored");
  const lookup = await request.get(`/api/v1/orders/${order.orderNumber}/`, {
    params: { email: buyer.email, token: order.token },
  });
  const history = (await lookup.json()).status_history as { to_status: string }[];
  expect(history.filter((entry) => entry.to_status === "paid"), "the order was paid once").toHaveLength(1);

  await trackAsGuest(page, buyer, order);
  await expect(page.getByText(/^paid$/i)).toBeVisible();

  // Staff ships it from the order cockpit.
  const staff = await rolePage(browser, "orders");
  const awb = await createShipment(staff, order.orderNumber);

  // The courier reports progress.
  await courierUpdate(request, awb, "In Transit");
  await courierUpdate(request, awb, "Delivered");

  await trackAsGuest(page, buyer, order);
  await expect(page.getByText(awb)).toBeVisible();
  await expect(page.getByText(/^delivered$/i).first()).toBeVisible();
  expect(policyReports, "the content security policy would block nothing").toEqual([]);
});

test("guest leaves before paying → takes the order back to the cart → orders again and pays", async ({ page }) => {
  const buyer = demoBuyer("comeback");
  const order = await guestCheckout(page, buyer);
  await page.goto("/cart");
  await expect(page.getByRole("heading", { name: "This order is not paid yet" })).toBeVisible();
  await expect(page.getByText(new RegExp(order.orderNumber))).toBeVisible();
  await page.getByRole("button", { name: "Change order" }).click();
  await expect(page.getByText(/its products are back in your cart/)).toBeVisible();
  await expect(page.getByRole("list", { name: "Products in your cart" }).getByRole("listitem")).toHaveCount(1);

  // The same again, and now paid from the cart page.
  await guestCheckout(page, buyer);
  await page.goto("/cart");
  await page.getByRole("button", { name: /^Pay now/ }).click();
  await page.getByRole("button", { name: "Simulate successful payment" }).click();
  await expect(page.getByText(/^Thank you\. Order .* is paid\.$/)).toBeVisible();
  await page.reload();
  await expect(page.getByText("Your cart is empty.")).toBeVisible();
  await expect(page.getByText("This order is not paid yet")).toBeHidden();
});
