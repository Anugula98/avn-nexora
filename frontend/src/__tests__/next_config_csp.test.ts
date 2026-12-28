import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";

async function connectSources(): Promise<string[]> {
  vi.resetModules();
  const { default: config } = await import("../../next.config");
  const [{ headers }] = await config.headers!();
  const policy = headers.find((header) => header.key === "Content-Security-Policy")!.value;
  return policy.split("; ").find((rule) => rule.startsWith("connect-src "))!.split(" ");
}

afterEach(() => vi.unstubAllEnvs());

describe("where the shop may send 3D files (PROD-117)", () => {
  it("allows the API's public address", async () => {
    vi.stubEnv("INTERNAL_API_URL", "");
    vi.stubEnv("PUBLIC_API_ORIGIN", "https://api.example.invalid");
    expect(await connectSources()).toContain("https://api.example.invalid");
  });

  it("falls back to the internal address, as on Render", async () => {
    vi.stubEnv("INTERNAL_API_URL", "https://backend.example.invalid/api/v1");
    vi.stubEnv("PUBLIC_API_ORIGIN", "");
    expect(await connectSources()).toContain("https://backend.example.invalid");
  });

  // The policy is fixed when the shop is built, so the address must reach the Docker build.
  it("reaches the Docker build", () => {
    expect(readFileSync("Dockerfile", "utf8")).toMatch(/^ARG PUBLIC_API_ORIGIN=/m);
    expect(readFileSync("../docker-compose.yml", "utf8")).toContain("PUBLIC_API_ORIGIN: ${PUBLIC_API_ORIGIN:-}");
  });
});
