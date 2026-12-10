import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiRequest } from "@/services/api";
import { mockApi } from "@/test/mockApi";

afterEach(() => vi.unstubAllGlobals());

async function failure(promise: Promise<unknown>): Promise<unknown> {
  try {
    await promise;
  } catch (err) {
    return err;
  }
  throw new Error("expected the request to fail");
}

describe("apiRequest error handling", () => {
  it.each([
    [401, { detail: "Authentication credentials were not provided." }, "Authentication credentials"],
    [403, { detail: "You do not have permission to perform this action." }, "do not have permission"],
    [404, { detail: "Not found." }, "Not found."],
    [422, { quantity: ["Ensure this value is greater than or equal to 1."] }, "greater than or equal to 1"],
    [500, null, "Request failed (500)"],
  ])("turns a %i response into an ApiError with the backend message", async (status, body, message) => {
    mockApi([{ path: "/orders/", status, body }]);
    const err = await failure(apiRequest("/orders/"));
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(status);
    expect((err as ApiError).message).toContain(message);
  });

  it("returns undefined for 204 No Content", async () => {
    mockApi([{ method: "DELETE", path: "/wishlist/3/", status: 204 }]);
    await expect(apiRequest("/wishlist/3/", { method: "DELETE" })).resolves.toBeUndefined();
  });

  it("turns a network failure into a readable ApiError", async () => {
    mockApi([{ path: "/orders/", networkError: true }]);
    const err = await failure(apiRequest("/orders/"));
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(0);
    expect((err as ApiError).message).toMatch(/could not reach the server/i);
  });

  it("times out a request that never answers", async () => {
    mockApi([{ path: "/orders/", hang: true }]);
    const err = await failure(apiRequest("/orders/", { timeoutMs: 50 }));
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(0);
    expect((err as ApiError).message).toMatch(/took too long/i);
  });

  it("lets a caller's own abort through unchanged", async () => {
    mockApi([{ path: "/orders/", hang: true }]);
    const controller = new AbortController();
    const pending = failure(apiRequest("/orders/", { signal: controller.signal }));
    controller.abort();
    const err = await pending;
    expect(err).not.toBeInstanceOf(ApiError);
    expect((err as Error).name).toBe("AbortError");
  });
});
