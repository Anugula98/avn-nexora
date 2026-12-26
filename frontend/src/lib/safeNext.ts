/** Pages that a customer should not be sent back to after signing in. */
const NOT_BACK_TO = /^\/(login|register|forgot-password|reset-password|verify-email|api)(\/|$)/;

/** The page to open after signing in. Only an address inside this site is accepted. */
export function safeNext(next: string | null | undefined, otherwise = "/account"): string {
  if (!next?.startsWith("/")) return otherwise;
  try {
    const url = new URL(next, "https://shop.invalid");
    const path = `${url.pathname}${url.search}${url.hash}`;
    return url.origin === "https://shop.invalid" && !path.startsWith("//") && !NOT_BACK_TO.test(url.pathname) ? path : otherwise;
  } catch {
    return otherwise;
  }
}

/** "/login?next=…" for a link on the page at `path`. */
export function signInHref(path: string | null, page: "/login" | "/register" = "/login"): string {
  const next = safeNext(path, "");
  return next && next !== "/" ? `${page}?next=${encodeURIComponent(next)}` : page;
}
