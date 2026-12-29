import type { NextConfig } from "next";
import { contentSecurityPolicy } from "./src/lib/csp";
import { isTestSite } from "./src/lib/testSite";

const backend = process.env.INTERNAL_API_URL?.replace(/\/$/, "");
// Where browsers send 3D files: the API's own address, if it has one (backend: PUBLIC_API_ORIGIN).
const uploads = process.env.PUBLIC_API_ORIGIN || backend;
const nextConfig: NextConfig = {
  output: "standalone",
  // Django routes end in "/". Without this, Next strips the slash, Django redirects back to it,
  // and every API call through the /api/v1 rewrite below loops until the browser gives up.
  skipTrailingSlashRedirect: true,
  // Security headers. nginx adds these in docker compose; on Render, Next serves pages itself.
  poweredByHeader: false,
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains; preload" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Content-Security-Policy", value: contentSecurityPolicy(uploads, process.env.NEXT_PUBLIC_SENTRY_DSN) },
          ...(isTestSite() ? [{ key: "X-Robots-Tag", value: "noindex, nofollow" }] : []),
        ],
      },
    ];
  },
  // F3 performance: the stylesheet was the main render-blocking request on mobile. Tailwind CSS is
  // small, so it is inlined into the HTML. Experimental in Next 16; see docs/F3_REPORT.md.
  experimental: {
    inlineCss: true,
    // Next cuts a body it passes on (the /api/v1 rewrite below) at 10 MB, and the request then hangs.
    // Our photos may be 10 MB, plus the form around them. Not higher: Next keeps the body in memory.
    // 3D files (up to 50 MB) do not come this way: the API hands out a link to its own address
    // (PUBLIC_API_ORIGIN, launch gate L-62).
    proxyClientMaxBodySize: 11 * 1024 * 1024,
  },
  async rewrites() {
    if (!backend || !/^https?:\/\//.test(backend)) return [];
    return [
      // "(.*)" keeps the trailing slash; ":path*" would drop it and Django would redirect.
      { source: "/api/v1/:path(.*)", destination: `${backend}/:path` },
      { source: "/media/:path*", destination: `${new URL(backend).origin}/media/:path*` },
    ];
  },
};

export default nextConfig;
