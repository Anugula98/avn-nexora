import { expect, test } from "@playwright/test";
import { staffApi, useRole, rolePage } from "../support/helpers";

test("support ticket, staff reply, and internal notes stay private", async ({ page, browser }) => {
  await useRole(page, "customer");
  await page.goto("/support");
  const subject = `DEMO printer jams ${Date.now()}`;
  await page.getByRole("combobox", { name: "Topic" }).selectOption("technical");
  await page.getByLabel("Subject").fill(subject);
  await page.getByLabel("What happened?").fill("DEMO: the extruder clicks after 10 minutes.");
  const created = page.waitForResponse((r) => r.url().endsWith("/support/tickets/") && r.request().method() === "POST");
  await page.getByRole("button", { name: "Send to support" }).click();
  const ticket = await (await created).json();
  await expect(page.getByText(`${ticket.ticket_number} — ${subject}`)).toBeVisible();

  // No staff support screen exists (recorded in docs/F3_REPORT.md): the agent uses the API.
  const agent = await rolePage(browser, "support");
  await staffApi(agent, "POST", `/support/tickets/${ticket.id}/reply/`, {
    body: "DEMO internal: suspect a worn gear.", direction: "internal",
  });
  await staffApi(agent, "POST", `/support/tickets/${ticket.id}/reply/`, {
    body: "DEMO reply: please lower the retraction to 0.8 mm.", direction: "outbound",
  });

  await page.reload();
  const item = page.getByRole("listitem", { name: `Ticket ${ticket.ticket_number}` });
  await expect(item.getByText("DEMO reply: please lower the retraction to 0.8 mm.")).toBeVisible();
  await expect(item.getByText("Support team")).toBeVisible();
  await expect(page.getByText("suspect a worn gear")).toHaveCount(0);
});
