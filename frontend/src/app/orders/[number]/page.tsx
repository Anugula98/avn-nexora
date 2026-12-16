import type { Metadata } from "next";
import { OrderDetails } from "@/components/orders/OrderDetails";

export const metadata: Metadata = {
  title: "Your Order | AVN Nexora",
  robots: { index: false, follow: false },
};

export default async function OrderPage({ params }: { params: Promise<{ number: string }> }) {
  return <OrderDetails number={decodeURIComponent((await params).number)} />;
}
