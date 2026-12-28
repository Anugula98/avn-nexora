/**
 * Content security policy of the shop (PROD-103), enforced since 2026-12-22. It ran in report-only
 * mode first: the browser tests and a Razorpay test payment on the live shop showed no reports.
 * The browser tests still fail on any violation.
 *
 * `apiUrl` is PUBLIC_API_ORIGIN, or else INTERNAL_API_URL: 3D files are uploaded straight to the
 * API's own address. Without it the browser blocks every upload (PROD-117).
 * `sentryDsn` is NEXT_PUBLIC_SENTRY_DSN: error reports go to its address.
 */
export function contentSecurityPolicy(apiUrl?: string, sentryDsn?: string): string {
  const origin = (url?: string) => (url && URL.canParse(url) ? new URL(url).origin : "");
  const razorpay = "https://*.razorpay.com";
  const cloudinary = "https://res.cloudinary.com";
  const rules: Record<string, string[]> = {
    "default-src": ["'self'"],
    // Next.js puts its page data into inline scripts; no eval in a production build.
    "script-src": ["'self'", "'unsafe-inline'", "https://checkout.razorpay.com"],
    "style-src": ["'self'", "'unsafe-inline'"],
    "img-src": ["'self'", "data:", "blob:", cloudinary, razorpay],
    "font-src": ["'self'", "data:"],
    "media-src": ["'self'", cloudinary],
    "connect-src": ["'self'", origin(apiUrl), origin(sentryDsn), "https://api.cloudinary.com", cloudinary, razorpay],
    "frame-src": [razorpay],
    "worker-src": ["'self'", "blob:"],
    "object-src": ["'none'"],
    "base-uri": ["'self'"],
    "form-action": ["'self'"],
    "frame-ancestors": ["'none'"],
  };
  return Object.entries(rules)
    .map(([name, sources]) => [name, ...sources.filter(Boolean)].join(" "))
    .join("; ");
}
