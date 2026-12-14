import { createRequire } from "node:module"; import fs from "node:fs";
const F = "E:/Django/AVN_NEXORA_final/frontend"; const require = createRequire(F + "/package.json"); const { chromium } = require("playwright");
const [, , base, out] = process.argv; const b64 = (p) => fs.readFileSync(p).toString("base64");
const font = (n, f) => `@font-face{font-family:"${n}";src:url(data:font/woff2;base64,${b64(`${F}/public/fonts/${f}`)});font-weight:300 800}`;
const html = `<style>${font("Grotesk", "space-grotesk-latin.woff2")}${font("Inter", "inter-latin.woff2")}
*{margin:0;box-sizing:border-box}body{width:1200px;height:630px;background:#101820 url(data:image/png;base64,${b64(base)}) center/cover;position:relative;color:#f8fafc;font-family:Inter}
.shade{position:absolute;inset:0;background:linear-gradient(90deg,#101820 22%,#101820e6 40%,#10182000 62%)}
.text{position:absolute;left:72px;top:0;height:630px;width:470px;display:flex;flex-direction:column;justify-content:center}
.brand{display:flex;align-items:center;gap:16px;font:700 38px Grotesk;margin-bottom:38px}.brand b{color:#57d6eb;font-weight:700}
.mark{display:grid;place-items:center;width:60px;height:60px;border-radius:12px;background:#0b1117;border:1px solid #3a4e5e}
h1{font:700 68px/1.05 Grotesk;letter-spacing:-2.5px}p{font-size:26px;line-height:1.4;color:#c5d5e4;margin-top:26px}</style>
<div class="shade"></div><div class="text"><div class="brand"><span class="mark"><svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="#57d6eb" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m6.08 9.5-3.5 1.6a1 1 0 0 0 0 1.81l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9a1 1 0 0 0 0-1.83l-3.5-1.59"/><path d="m6.08 14.5-3.5 1.6a1 1 0 0 0 0 1.81l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9a1 1 0 0 0 0-1.83l-3.5-1.59"/></svg></span><span>AVN <b>Nexora</b></span></div>
<h1>From first layer to finished part.</h1><p>3D printers, materials, parts and custom 3D printing</p></div>`;
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1200, height: 630 } }); await p.setContent(html); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(300); await p.screenshot({ path: out }); await b.close();
