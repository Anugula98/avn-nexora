import type { Metadata } from "next";
import { CorporateOrders } from "@/components/b2b/CorporateOrders";
import { getContact } from "@/services/about";
import { getSpoolPrices } from "@/services/help";

export const metadata: Metadata = {
  title: "Corporate Orders | AVN Nexora",
  description: "Filament by the pack and printed parts by the batch, for your business.",
};
export const revalidate = 30;

export default async function CorporateOrdersPage() {
  const [prices, contact] = await Promise.all([getSpoolPrices(), getContact()]);
  return <CorporateOrders prices={prices} contact={contact} />;
}
