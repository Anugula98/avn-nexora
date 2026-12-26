import { createServer, type Server } from "node:http";
import type { AddressInfo } from "node:net";
import type { ErrorEvent } from "@sentry/core";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanEvent, pageGroup } from "@/lib/errorReports";

const sentry = vi.hoisted(() => ({
  init: vi.fn(),
  captureException: vi.fn(),
  eventFiltersIntegration: vi.fn(),
  linkedErrorsIntegration: vi.fn(),
  dedupeIntegration: vi.fn(),
}));
vi.mock("@sentry/browser", () => sentry);

const DSN = "https://key@o1.ingest.example.invalid/2";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.clearAllMocks();
  vi.resetModules();
});

describe("what a report may hold", () => {
  it("names the page without the order number or token", () => {
    expect(pageGroup("/orders/AVN-1?token=x")).toBe("/orders");
    expect(pageGroup("/reset-password?token=x")).toBe("/reset-password");
    expect(pageGroup("/")).toBe("/");
  });

  it("drops the customer, emails and everything after ? in an address", () => {
    const event = cleanEvent({
      type: undefined,
      user: { email: "a@example.in" },
      request: { url: "https://shop.example/reset-password?token=secret" },
      breadcrumbs: [{ message: "secret" }],
      message: "for a@example.in",
      exception: {
        values: [{
          value: "a@example.in failed at https://shop.example/verify-email?token=secret now",
          stacktrace: { frames: [{ filename: "https://shop.example/verify-email?token=secret", lineno: 1 }] },
        }],
      },
    } as ErrorEvent);
    expect(JSON.stringify(event)).not.toMatch(/secret|a@example/);
    expect(event.exception?.values?.[0].value).toBe("[email] failed at https://shop.example/verify-email now");
  });
});

describe("errors in the visitor's browser", () => {
  it("loads nothing and sends nothing without a DSN", async () => {
    vi.stubEnv("NEXT_PUBLIC_SENTRY_DSN", "");
    const { reportError } = await import("@/lib/reportError");
    reportError(new Error("x"));
    await new Promise((done) => setTimeout(done, 20));
    expect(sentry.init).not.toHaveBeenCalled();
  });

  it("starts Sentry once, sends the error, and stops after five", async () => {
    vi.stubEnv("NEXT_PUBLIC_SENTRY_DSN", DSN);
    const { reportError } = await import("@/lib/reportError");
    reportError(undefined);
    reportError(Object.assign(new Error("already reported by the server"), { digest: "1" }));
    for (let i = 0; i < 9; i++) reportError(new Error(`x${i}`));
    await vi.waitFor(() => expect(sentry.captureException).toHaveBeenCalledTimes(5));
    expect(sentry.captureException.mock.calls[0][0].message).toBe("x0");
    expect(sentry.init).toHaveBeenCalledTimes(1);
    expect(sentry.init.mock.calls[0][0]).toMatchObject({ dsn: DSN, defaultIntegrations: false });
  });
});

describe("errors on the shop's server", () => {
  let server: Server;
  let bodies: string[];
  beforeEach(async () => {
    bodies = [];
    server = createServer((request, response) => {
      let body = "";
      request.on("data", (chunk) => (body += chunk));
      request.on("end", () => { bodies.push(body); response.end("{}"); });
    });
    await new Promise<void>((ready) => server.listen(0, "127.0.0.1", ready));
  });
  afterEach(() => { server.close(); });

  it("sends the error with the route's pattern and no request data", async () => {
    vi.stubEnv("SENTRY_DSN", `http://key@127.0.0.1:${(server.address() as AddressInfo).port}/2`);
    const { onRequestError } = await import("@/instrumentation");
    await onRequestError(
      new Error("no page for a@example.in"),
      { path: "/orders/AVN-1?token=secret", method: "GET", headers: { cookie: "session=secret" } },
      { routerKind: "App Router", routePath: "/orders/[number]", routeType: "render", renderSource: "server-rendering", revalidateReason: undefined },
    );
    expect(bodies).toHaveLength(1);
    expect(bodies[0]).toContain("no page for [email]");
    expect(bodies[0]).toContain("/orders/[number]");
    expect(bodies[0]).not.toMatch(/secret|AVN-1|a@example/);
  });

  it("sends nothing without a DSN", async () => {
    vi.stubEnv("SENTRY_DSN", "");
    const { reportServerError } = await import("@/lib/reportServerError");
    await reportServerError(new Error("x"), "/");
    expect(bodies).toHaveLength(0);
  });
});
