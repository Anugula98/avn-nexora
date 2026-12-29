import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Your Wishlist | AVN Nexora",
  description: "The products you saved at AVN Nexora.",
};

/** Only gives the page its title and description: the page itself runs in the browser and cannot. */
export default function Layout({ children }: { children: ReactNode }) {
  return children;
}
