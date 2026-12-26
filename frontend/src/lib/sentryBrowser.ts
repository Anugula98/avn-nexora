import {
  captureException, dedupeIntegration, eventFiltersIntegration, init, linkedErrorsIntegration,
} from "@sentry/browser";
import { cleanEvent, NO_CUSTOMER_DATA, pageGroup } from "@/lib/errorReports";

/** Only lib/reportError.ts loads this file. Named imports keep Sentry's screen recorder out of it. */
export function startSentry(dsn: string): (error: unknown) => void {
  init({
    dsn,
    environment: "production",
    dataCollection: NO_CUSTOMER_DATA,
    // Not Sentry's defaults: those record clicks, page addresses and every console message.
    defaultIntegrations: false,
    integrations: [eventFiltersIntegration(), linkedErrorsIntegration(), dedupeIntegration()],
    // Only our own code: browser extensions and Razorpay's window break for their own reasons.
    allowUrls: [window.location.origin],
    // A lost connection or a cancelled request is not a fault of the shop.
    ignoreErrors: ["AbortError", "Failed to fetch", "Load failed", /^NetworkError/],
    beforeSend: cleanEvent,
  });
  return (error) => {
    captureException(error, { tags: { part: "browser", page: pageGroup(window.location.pathname) } });
  };
}
