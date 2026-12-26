const DSN = process.env.NEXT_PUBLIC_SENTRY_DSN;
/** One broken page can fail in a loop; the free Sentry plan has a monthly limit. */
const MAX_PER_PAGE_LOAD = 5;

let sender: Promise<(error: unknown) => void> | undefined;
let sent = 0;

/**
 * Tell the team about an error in the visitor's browser. Does nothing without a DSN, and never throws.
 * Sentry's code is only downloaded when something breaks, so a normal visit stays as fast as before.
 */
export function reportError(error: unknown): void {
  if (!DSN || !error || sent >= MAX_PER_PAGE_LOAD) return;
  // Next.js puts a digest on errors of its server, which instrumentation.ts has already reported.
  if (typeof error === "object" && "digest" in error) return;
  sent += 1;
  sender ??= import("@/lib/sentryBrowser").then(({ startSentry }) => startSentry(DSN));
  sender.then((send) => send(error)).catch(() => undefined);
}
