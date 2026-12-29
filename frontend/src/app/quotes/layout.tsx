import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Your Quotations | AVN Nexora",
  description: "See the price of your custom 3D prints, accept a quotation and pay online.",
};

/** Only gives the page its title and description: the page itself runs in the browser and cannot. */
export default function Layout({ children }: { children: ReactNode }) {
  return children;
}
