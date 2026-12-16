"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { icons } from "@/components/ui/icons";
import { cn } from "@/lib/utils";
import { accountPages } from "./accountPages";

const links = [{ label: "Your details", href: "/account", icon: icons.account }, ...accountPages];

/** A page with the account menu on its left. Phones and tablets go back through "Account" above the title. */
export function AccountShell({ children }: { children: ReactNode }) {
  const current = usePathname();
  return (
    <div className="grid items-start gap-10 py-4 lg:grid-cols-[15rem_minmax(0,1fr)]">
      <nav aria-label="Account" className="sticky top-4 hidden lg:block">
        <ul className="space-y-1">
          {links.map(({ label, href, icon: Icon }) => (
            <li key={href}>
              <Link
                href={href} aria-current={href === current ? "page" : undefined}
                className={cn("flex min-h-12 items-center gap-3 rounded-md px-4 hover:bg-muted", href === current ? "bg-muted font-semibold text-primary" : "text-muted-foreground hover:text-foreground")}
              >
                <Icon size={20} className="shrink-0" aria-hidden="true" /> {label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      <div className="min-w-0 space-y-6">{children}</div>
    </div>
  );
}
