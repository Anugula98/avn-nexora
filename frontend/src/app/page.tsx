import type { Metadata } from "next";
import Link from "next/link";
import { getCompany, getStorefront, getStorefrontForCachedPage, shareMetadata } from "@/services/storefront";
import { getBanners } from "@/services/banners";
import { siteJsonLd } from "@/lib/site";
import { buttonVariants } from "@/components/ui/button";
import { Home3D } from "@/components/home3d/Home3D";

export async function generateMetadata(): Promise<Metadata> {
  const home = await getStorefront();
  const { openGraph, twitter } = shareMetadata(home);
  return {
    title: home?.seoTitle || home?.title || "AVN Nexora",
    description: home?.seoDescription || undefined,
    alternates: { canonical: "/" },
    openGraph: {
      ...openGraph,
      title: home?.seoTitle || home?.title || "AVN Nexora",
      description: home?.seoDescription || undefined,
    },
    twitter,
  };
}

export default async function HomePage() {
  const [home, banners, company] = await Promise.all([getStorefrontForCachedPage(), getBanners(), getCompany()]);
  if (!home) {
    return (
      <div className="store-empty">
        <h1>AVN Nexora</h1>
        <Link href="/shop" className={buttonVariants()}>Explore the shop</Link>
      </div>
    );
  }
  const jsonLd = siteJsonLd(
    process.env.NEXT_PUBLIC_SITE_URL || "http://localhost", home.seoDescription, company,
  );
  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd).replace(/</g, "\\u003c") }}
      />
      <Home3D home={home} banners={banners} />
    </>
  );
}
