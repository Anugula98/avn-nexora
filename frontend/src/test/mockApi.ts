import { vi } from "vitest";

export interface MockRoute {
  /** HTTP method, default GET. */
  method?: string;
  /** Path relative to the /api/v1 base, matched exactly (query string ignored) or by RegExp. */
  path: string | RegExp;
  status?: number;
  body?: unknown;
  /** Reject instead of responding, to simulate a network failure. */
  networkError?: boolean;
  /** Never respond; reject with AbortError only when the request's signal aborts. */
  hang?: boolean;
}

export interface RecordedCall {
  method: string;
  path: string;
  body: unknown;
}

/**
 * Replace global fetch with a router over `routes`. Unmatched requests answer 404 so a
 * missing route shows up as a visible failure in the test, never as a silent hang.
 */
export function mockApi(routes: MockRoute[]): RecordedCall[] {
  const calls: RecordedCall[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input), "http://localhost");
    const path = url.pathname.replace(/^\/api\/v1/, "");
    const method = (init.method || "GET").toUpperCase();
    let body: unknown = init.body;
    if (typeof body === "string") {
      try {
        body = JSON.parse(body);
      } catch {
        /* keep raw string */
      }
    }
    calls.push({ method, path, body });
    if (path === "/auth/csrf/") return new Response("{}", { status: 200 });
    const route = routes.find(
      (r) =>
        (r.method || "GET").toUpperCase() === method &&
        (typeof r.path === "string" ? r.path === path : r.path.test(path))
    );
    if (!route) {
      return new Response(JSON.stringify({ detail: `No mock for ${method} ${path}` }), {
        status: 404,
      });
    }
    if (route.networkError) throw new TypeError("Failed to fetch");
    if (route.hang) {
      return new Promise<Response>((_, reject) => {
        const signal = init.signal;
        const abort = () => reject(new DOMException("The operation was aborted.", "AbortError"));
        if (signal?.aborted) abort();
        signal?.addEventListener("abort", abort, { once: true });
      });
    }
    const status = route.status ?? 200;
    return new Response(status === 204 ? null : JSON.stringify(route.body ?? {}), { status });
  });
  vi.stubGlobal("fetch", fetchMock);
  return calls;
}
