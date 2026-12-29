import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Your Cart | AVN Nexora",
  description: "The products in your AVN Nexora cart, with the price and the delivery cost.",
};

/** Only gives the page its title and description: the page itself runs in the browser and cannot. */
export default function Layout({ children }: { children: ReactNode }) {
  return children;
}
