import { test, type Page } from "@playwright/test";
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
async function once(page: Page, path: string, labels: string[], gap: number) {
  await page.goto(path, { waitUntil: "commit" });
  for (const [i, label] of labels.entries()) { if (i === labels.length - 1) await page.waitForTimeout(gap); await page.getByLabel(label, { exact: true }).fill(label === "Email" ? `typed${i}@demo.invalid` : `typed ${i}`); }
  await page.waitForTimeout(600);
  const got: string[] = []; for (const label of labels) got.push(await page.getByLabel(label, { exact: true }).inputValue());
  return got.every((v) => v.startsWith("typed")) ? null : got;
}
const forms: [string, string[]][] = [["/support", ["Subject", "What happened?"]], ["/about", ["Your name", "Email", "Subject", "Message"]]];
for (const [path, labels] of forms) test(`typing ${path}`, async ({ page }, info) => {
  await useRole(page, "customer"); await page.addInitScript(spy);
  let bad = 0;
  for (let i = 0; i < 25; i++) {
    const gap = (i * 12 + info.repeatEachIndex * 3) % 300;
    const got = await once(page, path, labels, gap);
    if (got) { bad++; if (bad <= 2) console.log(`DIAG-FAIL ${path} gap=${gap} got=${JSON.stringify(got)}\n${(await page.evaluate(() => (window as unknown as { __v: string[] }).__v)).join("\n")}\nDIAG-END`); }
  }
  console.log(`DIAG-COUNT ${info.project.name} ${path} lost ${bad} of 25`);
});
