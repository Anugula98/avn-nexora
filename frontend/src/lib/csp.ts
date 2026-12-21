/**
 * Content security policy of the shop (PROD-103). Sent as Content-Security-Policy-Report-Only:
 * browsers report what it would block, and block nothing yet. Once the browser tests and the live
 * shop show no reports, send the same text as Content-Security-Policy.
 *
 * `apiUrl` is INTERNAL_API_URL: 3D files are uploaded straight to the API's own address.
 */
export function contentSecurityPolicy(apiUrl?: string): string {
  let api = "";
  try {
    api = apiUrl ? new URL(apiUrl).origin : "";
  } catch {
    api = "";
  }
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
    "connect-src": ["'self'", api, "https://api.cloudinary.com", cloudinary, razorpay],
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
