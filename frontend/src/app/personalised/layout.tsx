import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = { title: "Personalised Products | AVN Nexora" };

/** Only gives the page its title: the page itself runs in the browser and cannot. */
export default function Layout({ children }: { children: ReactNode }) {
  return children;
}
