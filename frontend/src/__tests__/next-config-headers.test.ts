// Found on Render staging (2026-12-11): storefront pages had no security headers. In docker
// compose nginx adds them (infrastructure/nginx/production.conf); on Render Next serves pages
// directly, so next.config.ts must set them itself.
import { describe, expect, it } from "vitest";
import nextConfig from "../../next.config";

async function rootHeaders() {
  const rules = (await nextConfig.headers?.()) ?? [];
  const rule = rules.find((r) => r.source === "/:path*");
  expect(rule, "a rule for every path").toBeDefined();
  return Object.fromEntries(rule!.headers.map((h) => [h.key.toLowerCase(), h.value]));
}

describe("security headers on every storefront response", () => {
  it("match the production nginx headers", async () => {
    const h = await rootHeaders();
    expect(h["strict-transport-security"]).toBe("max-age=31536000; includeSubDomains; preload");
    expect(h["x-content-type-options"]).toBe("nosniff");
    expect(h["x-frame-options"]).toBe("DENY");
    expect(h["referrer-policy"]).toBe("strict-origin-when-cross-origin");
  });

  it("does not advertise the framework", () => {
    expect(nextConfig.poweredByHeader).toBe(false);
  });
});
