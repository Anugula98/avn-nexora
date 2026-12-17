import Link from "next/link";

/** The way from an invoice or a return to its order. */
export function OrderLink({ number }: { number: string }) {
  return (
    <p className="text-sm text-muted-foreground">
      Order <Link href={`/orders/${encodeURIComponent(number)}`} className="inline-block break-all font-semibold text-primary underline">{number}</Link>
    </p>
  );
}
