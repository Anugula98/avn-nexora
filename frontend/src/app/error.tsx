"use client";

import Link from "next/link";
import { useEffect } from "react";
import { buttonVariants } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/states";
import { reportError } from "@/lib/reportError";

/** Shown inside the normal header and footer when a page breaks. */
export default function PageError({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
    reportError(error);
  }, [error]);
  return (
    <div className="mx-auto max-w-2xl py-8 md:py-16">
      <title>Something went wrong | AVN Nexora</title>
      <ErrorState
        heading="h1" title="Something went wrong"
        text="The page could not be shown. Please try again in a moment." onRetry={retry}
      >
        <Link href="/" className={buttonVariants({ variant: "outline" })}>Go to the homepage</Link>
      </ErrorState>
    </div>
  );
}
