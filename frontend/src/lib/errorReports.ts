import type { DataCollection, ErrorEvent } from "@sentry/core";

/** What the browser and the shop's server share when they report an error to Sentry. */

/** As in backend/config/sentry.py: reports hold no customer data. Sentry collects all of this by default. */
export const NO_CUSTOMER_DATA: DataCollection = {
  userInfo: false, // also stops Sentry from storing the visitor's address
  cookies: false,
  httpHeaders: false,
  httpBodies: [],
  urlQueryParams: false,
  stackFrameVariables: false,
};

/** "/legal/terms?token=x" -> "/legal": enough to find the page, nothing about the customer. */
export function pageGroup(path: string): string {
  return `/${path.split(/[?#]/)[0].split("/")[1] ?? ""}`;
}

/** Last check before sending: page addresses hold reset tokens, and a message may hold an email. */
export function cleanEvent(event: ErrorEvent): ErrorEvent {
  delete event.user;
  delete event.request;
  delete event.breadcrumbs;
  const clean = (text: string) =>
    text.replace(/[^\s@"'<>]+@[^\s@"'<>]+/g, "[email]").replace(/(https?:\/\/[^\s?#"']+)[?#][^\s"')]*/g, "$1");
  if (event.message) event.message = clean(event.message);
  for (const problem of event.exception?.values ?? []) {
    if (problem.value) problem.value = clean(problem.value);
    for (const frame of problem.stacktrace?.frames ?? []) {
      frame.filename = frame.filename?.split(/[?#]/)[0];
      frame.abs_path = frame.abs_path?.split(/[?#]/)[0];
    }
  }
  return event;
}
