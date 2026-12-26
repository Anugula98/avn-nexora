import type { paths } from "./generated/schema";

// Contract with the backend. `paths` is generated from backend/openapi (see docs/TESTING.md);
// a call to a path the backend does not serve fails `npm run typecheck`.
type Templated<S extends string> = S extends `${infer A}{${string}}${infer B}`
  ? `${A}${string}${Templated<B>}`
  : S;
type StripApiV1<S> = S extends `/api/v1${infer Rest}` ? Rest : never;
/** A backend path relative to the `/api/v1` base, e.g. `/catalog/products/${slug}/`. */
export type ApiPath = Templated<StripApiV1<keyof paths & string>>;
export type ApiPathWithQuery = ApiPath | `${ApiPath}?${string}`;

/** Absolute URL for a typed backend path, for server-side `fetch` with a custom base. */
export function apiUrl(base: string, path: ApiPathWithQuery): string {
  return `${base.replace(/\/$/, "")}${path}`;
}

/** Append a query string to a typed backend path, dropping empty values. */
export function withQuery(
  path: ApiPath,
  params: Record<string, string | number | undefined | null> = {}
): ApiPathWithQuery {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") query.set(key, String(value));
  }
  const qs = query.toString();
  return qs ? `${path}?${qs}` : path;
}

export class ApiError extends Error {
  status: number;
  details: Record<string, unknown> | null;

  constructor(message: string, status: number, details: Record<string, unknown> | null = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost/api/v1";

export function resolvePublicBackendUrl(path: string) {
  if (!path.startsWith("/") || path.startsWith("//") || !API_BASE.startsWith("http")) return path;
  return new URL(path, API_BASE).toString();
}

let cachedCsrfToken: string | null = null;

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp(`(^|;\\s*)${name}=([^;]*)`));
  return match ? decodeURIComponent(match[2]) : null;
}

async function ensureCsrfToken(): Promise<string | null> {
  let token = getCookie("csrftoken") || cachedCsrfToken;
  if (!token) {
    const resp = await fetch(`${API_BASE}/auth/csrf/`, {
      method: "GET",
      credentials: "include",
    }).catch(() => { throw new ApiError(NETWORK_ERROR_MESSAGE, 0); });
    if (resp.ok) {
      const data = (await resp.json().catch(() => null)) as { csrfToken?: string } | null;
      if (data && typeof data.csrfToken === "string" && data.csrfToken) {
        cachedCsrfToken = data.csrfToken;
      }
    }
    token = getCookie("csrftoken") || cachedCsrfToken;
  }
  return token;
}

function extractErrorMessage(data: unknown, fallback: string): string {
  if (!data || typeof data !== "object") return fallback;
  const record = data as Record<string, unknown>;
  if (typeof record.detail === "string") return record.detail;
  for (const value of Object.values(record)) {
    if (Array.isArray(value) && typeof value[0] === "string") {
      return value[0];
    }
    if (typeof value === "string") return value;
  }
  return fallback;
}

/** Default limit for one API call; a hung request otherwise leaves the page busy forever. */
export const DEFAULT_TIMEOUT_MS = 30_000;
/** For a form with a file: a 10 MB photo takes 80 seconds at 1 Mbit/s. */
export const UPLOAD_TIMEOUT_MS = 5 * 60_000;
export const NETWORK_ERROR_MESSAGE =
  "Could not reach the server. Check your connection and try again.";
export const TIMEOUT_ERROR_MESSAGE = "The server took too long to respond. Try again.";

export interface ApiRequestOptions extends RequestInit {
  /** Abort and throw `ApiError` (status 0) after this many milliseconds. */
  timeoutMs?: number;
  /** Return the response body as a Blob (a PDF), not JSON. Errors are still read as JSON. */
  asBlob?: boolean;
}

export async function apiRequest<T>(
  path: ApiPathWithQuery,
  options: ApiRequestOptions = {}
): Promise<T> {
  const {
    timeoutMs = options.body instanceof FormData ? UPLOAD_TIMEOUT_MS : DEFAULT_TIMEOUT_MS,
    signal: callerSignal,
    asBlob = false,
    ...init
  } = options;
  const method = (init.method || "GET").toUpperCase();
  const headers = new Headers(init.headers);
  if (typeof init.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  // One controller for both the timeout and the caller's own signal.
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);
  const forwardAbort = () => controller.abort();
  if (callerSignal?.aborted) controller.abort();
  callerSignal?.addEventListener("abort", forwardAbort, { once: true });

  try {
    if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
      const csrfToken = await ensureCsrfToken();
      if (csrfToken) {
        headers.set("X-CSRFToken", csrfToken);
      }
    }

    let response: Response;
    try {
      response = await fetch(`${API_BASE}${path}`, {
        ...init,
        method,
        headers,
        credentials: "include",
        signal: controller.signal,
      });
    } catch (err) {
      if (callerSignal?.aborted) throw err; // the caller cancelled: not an error to show
      throw new ApiError(timedOut ? TIMEOUT_ERROR_MESSAGE : NETWORK_ERROR_MESSAGE, 0);
    }

    if (response.status === 403 && !["GET", "HEAD", "OPTIONS"].includes(method)) {
      cachedCsrfToken = null;
    }

    if (response.status === 204) {
      return undefined as T;
    }

    if (asBlob && response.ok) {
      return (await response.blob()) as T;
    }

    let data: unknown = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }

    if (!response.ok) {
      const message = extractErrorMessage(data, `Request failed (${response.status})`);
      throw new ApiError(
        message,
        response.status,
        typeof data === "object" && data !== null ? (data as Record<string, unknown>) : null
      );
    }

    return data as T;
  } finally {
    clearTimeout(timer);
    callerSignal?.removeEventListener("abort", forwardAbort);
  }
}
