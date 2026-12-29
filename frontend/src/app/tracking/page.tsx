import type { Metadata } from "next";
import { TrackingForm } from "./TrackingForm";

export const metadata: Metadata = {
  title: "Track an Order | AVN Nexora",
  description: "See where your AVN Nexora order is, with the order number and your email.",
  robots: { index: false, follow: false },
};

export default async function TrackingPage({
  searchParams,
}: {
  searchParams: Promise<{ order?: string }>;
}) {
  const order = (await searchParams).order;
  return (
    <div className="mx-auto max-w-3xl space-y-6 py-4">
      <div>
        <h1 className="text-3xl font-bold tracking-tight md:text-4xl">Track an order</h1>
        <p className="mt-2 text-muted-foreground">
          If you are signed in, the order number is enough. If you ordered as a guest, also enter the email and the tracking code from checkout.
        </p>
      </div>
      <TrackingForm initialOrder={typeof order === "string" ? order.slice(0, 50) : ""} />
    </div>
  );
}
