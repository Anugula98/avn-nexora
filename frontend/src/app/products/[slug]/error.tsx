"use client";

import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/states";

/** The shop's API did not answer; the product itself may be fine. */
export default function ProductError({ retry }: { retry: () => void }) {
  return (
    <>
      <title>Product not loaded | AVN Nexora</title>
      <ErrorState
        heading="h1" title="This product could not be loaded"
        text="The shop is busy or restarting. Please try again in a moment." onRetry={retry}
      >
        <Link href="/shop" className={buttonVariants({ variant: "outline" })}>Back to shop</Link>
      </ErrorState>
    </>
  );
}
