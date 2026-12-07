import type { Metadata } from "next";
import { TrackingForm } from "./TrackingForm";

export const metadata: Metadata = {
  title: "Track an Order | AVN Nexora",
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
      <h1 className="text-4xl font-bold tracking-tight">Track an order</h1>
      <p className="text-muted-foreground">Sign in to track your order, or enter the email and tracking code from checkout.</p>
      <TrackingForm initialOrder={typeof order === "string" ? order.slice(0, 50) : ""} />
    </div>
  );
}
