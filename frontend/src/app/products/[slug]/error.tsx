"use client";

import Link from "next/link";

/** The shop's API did not answer; the product itself may be fine. */
export default function ProductError({ reset }: { reset: () => void }) {
  return (
    <div role="alert" className="space-y-4 py-16 text-center">
      <h1 className="text-2xl font-bold">This product could not be loaded</h1>
      <p className="text-sm text-muted-foreground">The shop is busy or restarting. Please try again in a moment.</p>
      <div className="flex justify-center gap-3">
        <button type="button" onClick={reset} className="store-button">Try again</button>
        <Link href="/shop" className="store-button store-button-secondary">Back to shop</Link>
      </div>
    </div>
  );
}
