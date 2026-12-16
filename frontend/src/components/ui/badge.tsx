import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva("inline-flex w-fit items-center gap-1.5 rounded-md px-2.5 py-0.5 text-sm font-semibold", {
  variants: {
    tone: {
      neutral: "bg-muted text-foreground",
      accent: "bg-primary text-primary-foreground",
      success: "bg-success/10 text-success",
      warning: "bg-warning/10 text-warning",
      danger: "bg-danger/10 text-danger",
    },
  },
  defaultVariants: { tone: "neutral" },
});

type Tone = VariantProps<typeof badgeVariants>["tone"];

export function Badge({ className, tone, ...props }: React.ComponentProps<"span"> & { tone?: Tone }) {
  return <span className={cn(badgeVariants({ tone }), className)} {...props} />;
}

const GOOD = ["paid", "delivered", "accepted", "approved", "completed", "resolved", "active", "refunded"];
const WAITING = ["pending", "pending_payment", "quoted", "preview_uploaded", "revision_requested"];
const BAD = ["cancelled", "rejected", "failed", "expired"];

/** "pending_payment" becomes "Pending payment". */
export function statusLabel(status: string): string {
  const words = status.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** The status of an order, quote, return or ticket. A status it does not know is shown without colour. */
export function StatusBadge({ status, ...props }: { status: string } & Omit<React.ComponentProps<"span">, "children">) {
  const tone = GOOD.includes(status) ? "success" : WAITING.includes(status) ? "warning" : BAD.includes(status) ? "danger" : "neutral";
  return <Badge tone={tone} {...props}>{statusLabel(status)}</Badge>;
}
