// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { unstable_doesMiddlewareMatch as matches } from "next/experimental/testing/server";
import { config, proxy } from "@/proxy";

// L-61: the shop tells the API whose request it passes on. What Next sends on is in the
// x-middleware-request-* headers of the answer.
const sent = (headers: Record<string, string>) => {
  const answer = proxy(new NextRequest("https://shop.example.in/api/v1/auth/login/", { headers }));
  return {
    ip: answer.headers.get("x-middleware-request-x-shop-client-ip"),
    secret: answer.headers.get("x-middleware-request-x-shop-proxy-secret"),
    cookie: answer.headers.get("x-middleware-request-cookie"),
  };
};

describe("the shop passes the visitor's address to the API", () => {
  beforeEach(() => {
    vi.stubEnv("CLIENT_IP_HEADER", "CF-Connecting-IP");
    vi.stubEnv("SHOP_PROXY_SECRET", "s3cret");
  });
  afterEach(() => vi.unstubAllEnvs());

  it("uses the header of its own proxy, never X-Forwarded-For", () => {
    expect(sent({ "cf-connecting-ip": "192.0.2.1", "x-forwarded-for": "203.0.113.1", cookie: "a=b" }))
      .toEqual({ ip: "192.0.2.1", secret: "s3cret", cookie: "a=b" });
  });

  it("drops an address the visitor sent in the shop's name", () => {
    const forged = { "x-shop-client-ip": "203.0.113.1", "x-shop-proxy-secret": "guess" };
    expect(sent({ "cf-connecting-ip": "192.0.2.1", ...forged }).ip).toBe("192.0.2.1");
    expect(sent(forged)).toEqual({ ip: null, secret: null, cookie: null });
  });

  it.each(["CLIENT_IP_HEADER", "SHOP_PROXY_SECRET"])("vouches for nobody without %s", (name) => {
    vi.stubEnv(name, "");
    expect(sent({ "cf-connecting-ip": "192.0.2.1" })).toEqual({ ip: null, secret: null, cookie: null });
  });

  it("runs for API calls, but not for uploads (Next would cut them at 10 MB) or pages", () => {
    const runs = (url: string, type?: string) =>
      matches({ config, url, headers: type ? { "content-type": type } : {}, nextConfig: {} });
    expect(runs("/api/v1/auth/login/", "application/json")).toBe(true);
    expect(runs("/api/v1/auth/password-reset/")).toBe(true);
    expect(runs("/api/v1/printing/upload/", "multipart/form-data; boundary=x")).toBe(false);
    expect(runs("/shop")).toBe(false);
  });
});
