"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { signInHref } from "@/lib/safeNext";

/** To the sign-in or register page, and back to this one afterwards. */
export function SignInLink({ to = "/login", className, children }: { to?: "/login" | "/register"; className?: string; children: ReactNode }) {
  return <Link href={signInHref(usePathname(), to)} className={className}>{children}</Link>;
}
