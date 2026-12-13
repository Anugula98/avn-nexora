import type { Metadata } from "next";
import Link from "next/link";
import { getStorefront } from "@/services/storefront";
import { SHARE_IMAGE, siteJsonLd } from "@/lib/site";
import { StorefrontHome } from "@/components/storefront/StorefrontHome";

export async function generateMetadata(): Promise<Metadata> {
  const home = await getStorefront();
  return {
    title: home?.seoTitle || home?.title || "AVN Nexora",
    description: home?.seoDescription || undefined,
    alternates: { canonical: "/" },
    openGraph: {
      title: home?.seoTitle || home?.title || "AVN Nexora",
      description: home?.seoDescription || undefined,
      type: "website",
      images: [SHARE_IMAGE],
    },
    twitter: { card: "summary_large_image", images: [SHARE_IMAGE] },
  };
}

export default async function HomePage() {
  const home = await getStorefront();
  if (!home) {
    return (
      <div className="store-empty">
        <h1>AVN Nexora</h1>
        <Link href="/shop" className="store-button">Explore the shop</Link>
      </div>
    );
  }
  const jsonLd = siteJsonLd(
    process.env.NEXT_PUBLIC_SITE_URL || "http://localhost", home.seoDescription,
  );
  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }}
      />
      <StorefrontHome home={home} landing />
    </>
  );
}
