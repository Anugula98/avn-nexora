import { describe, expect, it } from "vitest";
import { contentSecurityPolicy } from "@/lib/csp";

function rule(policy: string, name: string): string[] {
  const found = policy.split("; ").find((part) => part.startsWith(`${name} `));
  return found ? found.split(" ").slice(1) : [];
}

describe("content security policy", () => {
  const policy = contentSecurityPolicy("https://api.example.invalid/api/v1");

  it("allows the API's own address for 3D uploads", () => {
    expect(rule(policy, "connect-src")).toContain("https://api.example.invalid");
  });

  it("allows error reports to Sentry's address, without the key in it", () => {
    const sentry = contentSecurityPolicy(undefined, "https://key@o1.ingest.example.invalid/2");
    expect(rule(sentry, "connect-src")).toContain("https://o1.ingest.example.invalid");
    expect(sentry).not.toContain("key@");
  });

  it("allows Razorpay checkout and Cloudinary pictures", () => {
    expect(rule(policy, "script-src")).toContain("https://checkout.razorpay.com");
    expect(rule(policy, "frame-src")).toContain("https://*.razorpay.com");
    expect(rule(policy, "img-src")).toContain("https://res.cloudinary.com");
  });

  it("allows no eval, no plugins and no framing of the shop", () => {
    expect(policy).not.toContain("unsafe-eval");
    expect(rule(policy, "object-src")).toEqual(["'none'"]);
    expect(rule(policy, "frame-ancestors")).toEqual(["'none'"]);
  });

  it("works without an API address", () => {
    for (const value of [undefined, "", "not a url"]) {
      expect(rule(contentSecurityPolicy(value), "connect-src")[0]).toBe("'self'");
      expect(contentSecurityPolicy(value)).not.toContain("  ");
    }
  });
});
