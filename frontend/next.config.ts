import type { NextConfig } from "next";

const backend = process.env.INTERNAL_API_URL?.replace(/\/$/, "");
const nextConfig: NextConfig = {
  output: "standalone",
  // Django routes end in "/". Without this, Next strips the slash, Django redirects back to it,
  // and every API call through the /api/v1 rewrite below loops until the browser gives up.
  skipTrailingSlashRedirect: true,
  // F3 performance: the stylesheet was the main render-blocking request on mobile. Tailwind CSS is
  // small, so it is inlined into the HTML. Experimental in Next 16; see docs/F3_REPORT.md.
  experimental: {
    inlineCss: true,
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
