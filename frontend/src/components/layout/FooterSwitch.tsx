"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

/** The short footer in the checkout, the full one everywhere else. */
export function FooterSwitch({ checkout, children }: { checkout: ReactNode; children: ReactNode }) {
  return usePathname() === "/checkout" ? checkout : children;
}
