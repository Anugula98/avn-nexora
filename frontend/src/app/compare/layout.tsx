import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Compare Products | AVN Nexora",
  description: "Put 2 to 4 filaments or printed products side by side: price, material, size and print settings.",
};

/** Only gives the page its title and description: the page itself runs in the browser and cannot. */
export default function Layout({ children }: { children: ReactNode }) {
  return children;
}
