import type { NextConfig } from "next";

const backend = process.env.INTERNAL_API_URL?.replace(/\/$/, "");
const nextConfig: NextConfig = {
  output: "standalone",
  async rewrites() {
    if (!backend || !/^https?:\/\//.test(backend)) return [];
    return [
      { source: "/api/v1/:path*", destination: `${backend}/:path*` },
      { source: "/media/:path*", destination: `${new URL(backend).origin}/media/:path*` },
    ];
  },
};

export default nextConfig;
