import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Checkout | AVN Nexora",
  description: "Enter your address, see the delivery cost and pay by UPI, card, net banking or wallet.",
};

/** Only gives the page its title and description: the page itself runs in the browser and cannot. */
export default function Layout({ children }: { children: ReactNode }) {
  return children;
}
