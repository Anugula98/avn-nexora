import type { Instrumentation } from "next";

export const onRequestError: Instrumentation.onRequestError = async (error, _request, context) => {
  const { reportServerError } = await import("@/lib/reportServerError");
  // The route's pattern ("/products/[slug]"), never the address the customer opened.
  await reportServerError(error, context.routePath).catch(() => undefined);
};
