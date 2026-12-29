import type { Metadata } from "next";
import { CatalogListing, type CatalogParams } from "@/components/catalog/CatalogListing";

export const metadata: Metadata = {
  title: "Search the Catalog | AVN Nexora",
  description: "Search filament, printed gifts, models and home decor at AVN Nexora.",
  robots: { index: false, follow: true },
};

export default async function SearchPage({ searchParams }: { searchParams: Promise<CatalogParams> }) {
  return <CatalogListing route="/search" params={await searchParams} />;
}
