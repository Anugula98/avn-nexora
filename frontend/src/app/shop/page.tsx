import type { Metadata } from "next";
import { CatalogListing, type CatalogParams } from "@/components/catalog/CatalogListing";

export const metadata: Metadata = {
  title: "Shop 3D Printers, Filaments & Parts | AVN Nexora",
  description: "Browse 3D printers, scanners, filaments, resins, accessories and spare parts.",
  alternates: { canonical: "/shop" },
};

export const dynamic = "force-dynamic";

export default async function ShopPage({ searchParams }: { searchParams: Promise<CatalogParams> }) {
  return <CatalogListing route="/shop" params={await searchParams} />;
}
