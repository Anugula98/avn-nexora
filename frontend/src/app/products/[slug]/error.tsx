"use client";

import Link from "next/link";
import { Button, buttonVariants } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/states";

export default function ProductError({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="py-12">
      <ErrorState
        title="Could not load this product right now"
        heading="h1"
        text="Our server may be waking up. Please try again in a moment."
        onRetry={reset}
      >
        <Button onClick={reset}>Try again</Button>
        <Link href="/shop" className={buttonVariants({ variant: "outline" })}>
          Back to shop
        </Link>
      </ErrorState>
    </div>
  );
}
