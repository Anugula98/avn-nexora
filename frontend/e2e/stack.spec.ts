import { expect, test } from "@playwright/test";

// The frontend origin proxies /api/v1 to Django. Django routes end in "/", so the proxy must
// pass the slash through instead of redirecting.
test.describe("same-origin API proxy", () => {
  test("GET reaches the backend without a redirect", async ({ request }) => {
    const res = await request.get("/api/v1/catalog/products/", { maxRedirects: 0 });
    expect(res.status()).toBe(200);
    expect((await res.json()).results.length).toBeGreaterThan(0);
  });

  test("POST reaches the backend without a redirect", async ({ request }) => {
    const res = await request.post("/api/v1/auth/login/", { data: {}, maxRedirects: 0 });
    expect([400, 403]).toContain(res.status());
  });

  test("pages still answer with and without a trailing slash", async ({ request }) => {
    expect((await request.get("/shop")).status()).toBe(200);
    expect((await request.get("/shop/")).status()).toBe(200);
  });
});
