import type { Metadata } from "next";
import { CatalogListing, type CatalogParams } from "@/components/catalog/CatalogListing";
import { getStorefront } from "@/services/storefront";

/** Names only what is on sale. */
export async function generateMetadata(): Promise<Metadata> {
  const types = (await getStorefront())?.productTypes ?? [];
  const words = types.length === 1 && types[0] === "filament"
    ? { title: "Shop 3D Printing Filament | AVN Nexora", description: "Browse 3D printing filament by material and colour, with prices and print settings." }
    : types.includes("printer")
      ? { title: "Shop 3D Printers, Filaments & Parts | AVN Nexora", description: "Browse 3D printers, filaments, accessories and spare parts." }
      : { title: "Shop 3D Printing Supplies | AVN Nexora", description: "Browse 3D printing materials and supplies." };
  return { ...words, alternates: { canonical: "/shop" } };
}

export const dynamic = "force-dynamic";

export default async function ShopPage({ searchParams }: { searchParams: Promise<CatalogParams> }) {
  return <CatalogListing route="/shop" params={await searchParams} />;
}
