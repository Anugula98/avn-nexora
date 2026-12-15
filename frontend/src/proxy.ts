import { NextResponse, type NextRequest } from "next/server";

// Tells Django which visitor an API call is from (launch gate L-61). On Render the shop passes
// /api/v1 on to the API (rewrites in next.config.ts), so the API's own proxy only sees this server.
// X-Forwarded-For cannot help: a visitor can write it. The secret proves to Django that the address
// comes from the shop. Counterpart: get_client_ip in backend/common/ratelimit.py.
export function proxy(request: NextRequest) {
  const headers = new Headers(request.headers);
  headers.delete("x-shop-client-ip");
  headers.delete("x-shop-proxy-secret");

  const secret = process.env.SHOP_PROXY_SECRET?.trim();
  const source = process.env.CLIENT_IP_HEADER?.trim();
  // In a list only the last value counts: proxies add at the end.
  const visitor = source && request.headers.get(source)?.split(",").pop()?.trim();
  if (secret && visitor) {
    headers.set("x-shop-client-ip", visitor);
    headers.set("x-shop-proxy-secret", secret);
  }
  return NextResponse.next({ request: { headers } });
}

export const config = {
  matcher: [
    {
      source: "/api/v1/:path*",
      // Not for file uploads: Next keeps only the first 10 MB of a body that passes through here.
      missing: [{ type: "header", key: "content-type", value: "multipart/form-data.*" }],
    },
  ],
};
