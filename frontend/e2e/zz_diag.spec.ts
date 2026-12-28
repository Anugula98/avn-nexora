import { test } from "@playwright/test";
import { useRole } from "./support/helpers";
/** Records every change of a text field's value and who made it. */
const spy = () => {
  const w = window as unknown as { __v: string[] }; w.__v = [];
  const say = (s: string) => w.__v.push(`${performance.now().toFixed(1)} ${s}`);
  const who = () => (new Error().stack ?? "").split("\n").slice(2, 9).map((l) => l.replace(/http:\/\/localhost:3000\/_next\/static\/chunks\//, "").slice(0, 60)).join(" < ");
  for (const [P, tag] of [[HTMLTextAreaElement, "TA"], [HTMLInputElement, "IN"]] as const) for (const prop of ["value", "defaultValue"]) {
    const d = Object.getOwnPropertyDescriptor(P.prototype, prop)!;
    Object.defineProperty(P.prototype, prop, { ...d, set(v) {
      if ((this as HTMLElement).closest?.("main form")) { const was = this.value; d.set!.call(this, v); say(`${tag}#${this.id} ${prop}= "${v}" was "${was}" now "${this.value}" :: ${who()}`); } else d.set!.call(this, v);
    } });
  }
  for (const type of ["focusin", "beforeinput", "input", "change"]) {
    const log = (e: Event) => { const n = e.target as HTMLInputElement; if (n.closest?.("main form")) say(`event ${type} ${n.nodeName}#${n.id} "${n.value}" react=${Object.keys(n).some((k) => k.startsWith("__react"))}`); };
    window.addEventListener(type, log, true);
    window.addEventListener(type, (e) => { const n = e.target as HTMLInputElement; if (n.closest?.("main form")) say(`  after ${type} ${n.nodeName} "${n.value}"`); });
  }
};
test("exact steps", async ({ browser }, info) => {
  let bad = 0; const LOADS = 25;
  for (let i = 0; i < LOADS; i++) {
    const context = await browser.newContext(info.project.use as object); const page = await context.newPage();
    await useRole(page, "customer"); await page.addInitScript(spy);
    await page.goto("/support");
    await page.getByRole("combobox", { name: "Topic" }).selectOption("technical");
    await page.getByLabel("Subject").fill("DEMO printer jams");
    await page.getByLabel("What happened?").fill("DEMO: the extruder clicks after 10 minutes.");
    await page.waitForTimeout(250);
    const got = [await page.getByRole("combobox", { name: "Topic" }).inputValue(), await page.getByLabel("Subject").inputValue(), await page.getByLabel("What happened?").inputValue()];
    if (got.some((v) => !v) || got[0] !== "technical") { bad++; if (bad <= 2) console.log(`DIAG-FAIL got=${JSON.stringify(got)}\n${(await page.evaluate(() => (window as unknown as { __v: string[] }).__v)).join("\n")}\nDIAG-END`); }
    await context.close();
  }
  console.log(`DIAG-COUNT ${process.env.ARM} ${info.project.name} lost ${bad} of ${LOADS}`);
});
