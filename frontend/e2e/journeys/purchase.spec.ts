import { expect, test } from "@playwright/test";
import { courierUpdate, demoBuyer, paymentWebhook, rolePage, watchSecurityPolicy } from "../support/helpers";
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
  await staff.goto("/admin/orders");
  await staff.getByPlaceholder(/Search order/i).fill(order.orderNumber);
  await staff.getByRole("button", { name: "Filter" }).click();
  const row = staff.getByRole("row").filter({ hasText: order.orderNumber });
  const created = staff.waitForResponse((r) => r.url().includes("/admin/shipping/shipments/") && r.request().method() === "POST");
  await row.getByRole("button", { name: "Create Shipment" }).click();
  const shipment = await (await created).json();
  expect(shipment.awb_number).toBeTruthy();

  // The courier reports progress.
  await courierUpdate(request, shipment.awb_number, "In Transit");
  await courierUpdate(request, shipment.awb_number, "Delivered");

  await trackAsGuest(page, buyer, order);
  await expect(page.getByText(shipment.awb_number)).toBeVisible();
  await expect(page.getByText(/^delivered$/i).first()).toBeVisible();
  expect(policyReports, "the content security policy would block nothing").toEqual([]);
});
