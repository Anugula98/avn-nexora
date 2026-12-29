import type { MetadataRoute } from "next";
import { isTestSite } from "@/lib/testSite";

export default function robots(): MetadataRoute.Robots {
  const site = process.env.NEXT_PUBLIC_SITE_URL?.replace(/\/$/, "");
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: ["/account/", "/checkout", "/admin/", "/cms-admin/", "/api/"],
    },
    sitemap: site && !isTestSite() ? `${site}/sitemap.xml` : undefined,
  };
}
