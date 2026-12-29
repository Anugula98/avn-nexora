"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { buttonVariants } from "@/components/ui/button";
import { useSignedIn } from "@/hooks/useSignedIn";
import { AuthTitle } from "./AuthFrame";

/** The form to sign in or register, unless the customer is signed in already. */
export function GuestOnly({ next, children }: { next: string; children: ReactNode }) {
  if (!useSignedIn()) return children;
  return (
    <div role="status" className="grid gap-4">
      <AuthTitle title="You are signed in" text="To use another account, sign out on your account page first." />
      <Link href={next} className={buttonVariants({ size: "lg" })}>Continue</Link>
      {next !== "/account" && <Link href="/account" className="pg-link inline-flex min-h-11 items-center justify-self-start">Your account</Link>}
    </div>
  );
}
