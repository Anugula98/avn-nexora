import { expect, test } from "@playwright/test";
import { courierUpdate, demoBuyer, rolePage } from "../support/helpers";
import { guestCheckout, payWithTestCheckout, trackAsGuest } from "../support/shop";

test("guest browse → cart → checkout → pay → shipped → delivered", async ({ page, browser, request }) => {
  const buyer = demoBuyer("purchase");
  const order = await guestCheckout(page, buyer);
  await payWithTestCheckout(page);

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
});
