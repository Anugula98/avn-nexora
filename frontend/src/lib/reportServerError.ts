import { createStackParser, createTransport, Scope } from "@sentry/core";
import { nodeStackLineParser, ServerRuntimeClient } from "@sentry/core/server";
import { cleanEvent, NO_CUSTOMER_DATA } from "@/lib/errorReports";

let client: ServerRuntimeClient | undefined;

function getClient(dsn: string): ServerRuntimeClient {
  // Sentry's own core, without its Node package: that one brings 40 more packages for tracing.
  client ??= new ServerRuntimeClient({
    dsn,
    environment: process.env.SENTRY_ENVIRONMENT || undefined,
    platform: "node",
    dataCollection: NO_CUSTOMER_DATA,
    integrations: [],
    stackParser: createStackParser(nodeStackLineParser()),
    transport: (options) =>
      createTransport(options, async (request) => {
        const response = await fetch(options.url, {
          method: "POST",
          body: request.body as BodyInit,
          headers: options.headers,
          cache: "no-store",
          signal: AbortSignal.timeout(5000),
        });
        return {
          statusCode: response.status,
          headers: {
            "x-sentry-rate-limits": response.headers.get("X-Sentry-Rate-Limits"),
            "retry-after": response.headers.get("Retry-After"),
          },
        };
      }),
    beforeSend: cleanEvent,
  });
  return client;
}

/** Tell the team that the shop's server could not build a page. Does nothing without SENTRY_DSN. */
export async function reportServerError(error: unknown, route: string): Promise<void> {
  const dsn = process.env.SENTRY_DSN;
  if (!dsn) return;
  const scope = new Scope();
  scope.setTags({ part: "shop server", page: route });
  const reporter = getClient(dsn);
  reporter.captureException(error, undefined, scope);
  await reporter.flush(5000);
}
