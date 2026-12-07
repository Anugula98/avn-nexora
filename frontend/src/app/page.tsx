import type { Metadata } from "next";
import Link from "next/link";
import { getStorefront } from "@/services/storefront";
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
    },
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
  return <StorefrontHome home={home} />;
}
