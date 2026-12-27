import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { BrandTiles } from "@/components/storefront/BrandTiles";
import { PageHeader } from "@/components/ui/page-header";
import { getStorefront } from "@/services/storefront";

export const metadata: Metadata = {
  title: "Top Brands | AVN Nexora",
  description: "Shop 3D printing products by brand.",
  alternates: { canonical: "/brands" },
};
export const revalidate = 30;

export default async function BrandsPage() {
  const brands = (await getStorefront())?.brands ?? [];
  if (!brands.length) notFound();
  return (
    <div className="pg pg-plain">
      <PageHeader title="Top Brands" />
      <BrandTiles brands={brands} />
    </div>
  );
}
