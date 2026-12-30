import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { DEMO_PASSWORD, demoUser, putSomethingInTheCart, totp } from "./support/helpers";

// The six redesigned pages: custom printing, corporate orders, support, about, and signing in.
const PAGES = ["/custom-print", "/b2b", "/support", "/about", "/login", "/register", "/forgot-password", "/reset-password"];
const WIDTHS = [360, 390, 768, 1024, 1440];

/** Another visitor: the shop allows only a few tries a minute from one address. */
async function anotherVisitor(page: Page) {
  const part = () => 1 + Math.floor(Math.random() * 254);
  await page.setExtraHTTPHeaders({ "X-Forwarded-For": `10.${part()}.${part()}.${part()}` });
}

for (const theme of ["dark", "light"]) {
  test(`nothing is cut or scrolls sideways, ${theme} theme`, async ({ page }) => {
    test.setTimeout(120_000);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.addInitScript((t) => window.localStorage.setItem("avn-theme", t), theme);
    const problems: string[] = [];
    for (const route of PAGES) {
      await page.goto(route);
      await page.locator("main h1").first().waitFor();
      for (const width of WIDTHS) {
        await page.setViewportSize({ width, height: 900 });
        problems.push(...await page.evaluate((where) => {
          const found: string[] = [];
          if (document.documentElement.scrollWidth > window.innerWidth) found.push(`${where} scrolls sideways`);
          for (const element of document.querySelectorAll<HTMLElement>("main h1, main h2, main h3, main button, main a, main label, main p, main dd")) {
            const box = element.getBoundingClientRect();
            if (!box.width || element.closest(".sr-only")) continue;
            if (box.left < -1 || box.right > window.innerWidth + 1 || (element.scrollWidth > element.clientWidth + 2 && getComputedStyle(element).display !== "inline")) {
              found.push(`${where} cuts "${element.textContent?.trim().slice(0, 40)}"`);
            }
          }
          return found;
        }, `${route} at ${width}`));
      }
    }
    expect(problems).toEqual([]);
  });
}

test("every control can be reached by keyboard and shows where the focus is", async ({ page, browserName }) => {
  test.skip(browserName === "webkit", "Safari reaches links with Option and Tab");
  test.setTimeout(90_000);
  for (const route of ["/custom-print", "/b2b", "/support", "/login"]) {
    await page.goto(route);
    await page.waitForLoadState("networkidle");
    await page.locator("main").evaluate((main) => { main.tabIndex = -1; main.focus(); });
    const reached = new Set<string>();
    for (let i = 0; i < 60; i += 1) {
      await page.keyboard.press("Tab");
      const now = await page.evaluate(() => {
        const element = document.activeElement as HTMLElement;
        if (!element.closest("main")) return null;
        const seen = (item: Element | null) => {
          const style = item && getComputedStyle(item);
          return !!style && ((style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0) || style.boxShadow !== "none");
        };
        const name = element.getAttribute("aria-label") || element.id || element.textContent?.trim().slice(0, 30) || element.tagName;
        return { name, visible: seen(element) || seen(element.parentElement) };
      });
      if (!now) break;
      expect(now.visible, `${route}: focus is visible on ${now.name}`).toBe(true);
      reached.add(now.name);
    }
    const all = await page.locator("main").locator("a[href], button:enabled, input:enabled, select:enabled, textarea:enabled, summary").count();
    expect(reached.size, `${route}: ${[...reached].join(", ")}`).toBeGreaterThan(Math.min(all, 60) * 0.6);
  }
});

test("the forms of Corporate Orders and About arrive", async ({ page }) => {
  await anotherVisitor(page);
  await page.goto("/b2b#enterprise-enquiry");
  await page.getByLabel("Company name").fill("DEMO Robotics");
  await page.getByLabel("Contact name").fill("DEMO Asha");
  await page.getByLabel("Work email").fill("asha@demo.avnnexora.invalid");
  await page.getByRole("combobox", { name: "Quantity" }).selectOption({ index: 1 });
  await page.getByLabel("What do you need?").fill("DEMO clips in black PETG");
  const enquiry = page.waitForResponse((r) => r.url().endsWith("/b2b/enquiries/"));
  await page.getByRole("button", { name: "Send enquiry" }).click();
  expect((await enquiry).status()).toBe(201);
  await expect(page.getByRole("status").filter({ hasText: "Ref:" })).toBeVisible();

  await page.goto("/about");
  await page.getByLabel("Your name").fill("DEMO Asha");
  await page.getByLabel("Email", { exact: true }).fill("asha@demo.avnnexora.invalid");
  await page.getByLabel("Topic").selectOption("custom_print");
  await page.getByLabel("Subject").fill("DEMO question");
  await page.getByLabel("Message").fill("DEMO: can you print this in black?");
  const inquiry = page.waitForResponse((r) => r.request().method() === "POST" && r.url().includes("/api/v1/"));
  await page.getByRole("button", { name: "Send message" }).click();
  expect((await inquiry).status()).toBe(201);
  await expect(page.getByText(/SUP-/)).toBeVisible();
});

test("signing in: wrong password, then right, back to the page, with the guest's cart", async ({ page }) => {
  await anotherVisitor(page);
  await putSomethingInTheCart(page);
  await page.goto("/login?next=/cart");
  await page.getByLabel("Email").fill(demoUser("customer2").email);
  await page.getByLabel("Password", { exact: true }).fill("not-the-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator("[data-form-message]")).toHaveText("Email or password is not right.");
  await expect(page.locator("[data-form-message]")).toBeFocused();
  await expect(page.getByLabel("Email")).toHaveValue(demoUser("customer2").email);
  await page.getByLabel("Password", { exact: true }).fill(DEMO_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL("**/cart");
  await expect(page.getByRole("link", { name: /Proceed to Checkout/i })).toBeVisible();
  const stored = await page.evaluate(() => JSON.stringify([{ ...localStorage }, { ...sessionStorage }]));
  expect(stored).not.toContain(DEMO_PASSWORD);
});

test("signing in with an authenticator: a wrong code, then the right one; other sites are refused", async ({ page }) => {
  await anotherVisitor(page);
  const staff = demoUser("quotes");
  await page.goto("/login?next=https://example.com/");
  await page.getByLabel("Email").fill(staff.email);
  await page.getByLabel("Password", { exact: true }).fill(DEMO_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  const code = page.getByLabel("6-digit code");
  await expect(code).toBeFocused();
  const right = totp(staff.mfa_secret, Date.now() + 30_000);
  await code.fill(right === "000000" ? "111111" : "000000");
  await page.getByRole("button", { name: "Verify and sign in" }).click();
  await expect(page.getByText(/That code is not right/)).toBeVisible();
  await expect(code).toHaveAttribute("aria-invalid", "true");
  await code.fill(totp(staff.mfa_secret, Date.now() + 30_000));
  await page.getByRole("button", { name: "Verify and sign in" }).click();
  await page.waitForURL("**/account");
});

test("registering shows the shop's own reasons; a reset says the same for any address", async ({ page }) => {
  await anotherVisitor(page);
  await page.goto("/register");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByLabel("Full name")).toBeFocused();
  await page.getByLabel("Full name").fill("DEMO Buyer");
  await page.getByLabel("Email").fill(`common-${Date.now()}@demo.avnnexora.invalid`);
  await page.getByLabel("Phone").fill("+91 98765 43210");
  await page.getByLabel("Password", { exact: true }).fill("password1234");
  await page.getByRole("checkbox", { name: /I am 18 or older/ }).check();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText(/too common/)).toBeVisible();
  await expect(page.getByLabel("Password", { exact: true })).toBeFocused();

  for (const email of [demoUser("customer2").email, "nobody@demo.avnnexora.invalid"]) {
    await page.goto("/forgot-password");
    await page.getByLabel("Email").fill(email);
    await page.getByRole("button", { name: "Send reset link" }).click();
    await expect(page.getByText(`If an account uses ${email}, a reset link is on its way.`)).toBeVisible();
  }
});

const file = (name: string, content: string | Buffer) => ({
  name, mimeType: "application/octet-stream", buffer: typeof content === "string" ? Buffer.from(content) : content,
});
const OBJ = "v 0 0 0\nv 20 0 0\nv 0 20 0\nv 0 0 20\nf 1 3 2\nf 1 2 4\nf 1 4 3\nf 2 3 4\n";
const FILES: { kind: string; upload: string | ReturnType<typeof file>; then: "opens" | RegExp }[] = [
  { kind: "STL", upload: path.join(__dirname, "fixtures", "demo-cube.stl"), then: "opens" },
  { kind: "OBJ", upload: file("part.obj", OBJ), then: "opens" },
  { kind: "3MF", upload: path.join(__dirname, "fixtures", "demo-part.3mf"), then: "opens" },
  { kind: "STEP", upload: file("part.step", "ISO-10303-21;\nHEADER;\nENDSEC;\nEND-ISO-10303-21;\n"), then: /STEP file\. An engineer will check it by hand\./ },
  { kind: "broken", upload: file("broken.stl", "this is not a model"), then: /\S.{15,}/ },
  { kind: "very large", upload: file("huge.stl", Buffer.alloc(11 * 1024 * 1024, " ")), then: /MB/ },
];

for (const { kind, upload, then } of FILES) {
  test(`a ${kind} file ${then === "opens" ? "opens with its size and weight" : "gets a clear answer"}`, async ({ page }) => {
    await page.goto("/custom-print");
    const input = page.locator("#model-file-input");
    await expect(input).toBeEnabled();
    await input.setInputFiles(upload);
    if (then === "opens") {
      await expect(page.locator("dd").filter({ hasText: "20 × 20 × 20 mm" })).toBeVisible({ timeout: 30_000 });
      await expect(page.locator("dd").filter({ hasText: /^About/ })).toBeVisible();
      await expect(page.getByRole("button", { name: "Cut open" })).toHaveCount(0); // only our sample part
    } else {
      const answer = kind === "STEP" ? page.getByText(then) : page.getByRole("alert").filter({ hasText: then }).first();
      await expect(answer).toBeVisible({ timeout: 30_000 });
      console.log(`${kind}: ${(await answer.textContent())?.trim()}`);
    }
  });
}
