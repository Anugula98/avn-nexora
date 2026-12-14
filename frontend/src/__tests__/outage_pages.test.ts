import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

/** What pages receive while the API is down (A4 outage drills). */
describe("while the API is down", () => {
  beforeEach(() => {
    vi.resetModules();
    vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 503 })));
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  });

  it("does not report an empty catalogue", async () => {
    const { fetchProducts } = await import("@/services/catalog");
    await expect(fetchProducts()).rejects.toThrow("503");
  });

  it("fails the home page refresh, so the last good page stays", async () => {
    vi.stubEnv("NODE_ENV", "production");
    const { getStorefront, getStorefrontForCachedPage } = await import("@/services/storefront");
    await expect(getStorefrontForCachedPage()).rejects.toThrow("503");
    await expect(getStorefront()).resolves.toBeNull(); // header and footer use their defaults
  });

  it("still builds without the API", async () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("NEXT_PHASE", "phase-production-build");
    const { getStorefrontForCachedPage } = await import("@/services/storefront");
    await expect(getStorefrontForCachedPage()).resolves.toBeNull();
  });

  it("treats an unpublished home page as empty, not as an outage", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 404 })));
    vi.stubEnv("NODE_ENV", "production");
    const { getStorefrontForCachedPage } = await import("@/services/storefront");
    await expect(getStorefrontForCachedPage()).resolves.toBeNull();
  });
});
