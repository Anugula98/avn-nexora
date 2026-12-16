import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** A grey shape in place of content that is on its way. */
export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden="true" className={cn("animate-pulse rounded-md bg-muted", className)} />;
}

/** Announces the wait once; the shapes inside are hidden from screen readers. */
export function Loading({ label = "Loading…", className, children }: { label?: string; className?: string; children: ReactNode }) {
  return <div role="status" className={className}><span className="sr-only">{label}</span>{children}</div>;
}

/** Product cards. */
export function SkeletonCards({ count = 8 }: { count?: number }) {
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-3 xl:grid-cols-4">
      {Array.from({ length: count }, (_, index) => (
        <div key={index} className="space-y-3">
          <Skeleton className="aspect-square rounded-xl" />
          <Skeleton className="h-5 w-4/5" />
          <Skeleton className="h-5 w-2/5" />
        </div>
      ))}
    </div>
  );
}

/** A list, such as orders or invoices. */
export function SkeletonRows({ count = 3 }: { count?: number }) {
  return <div className="space-y-4">{Array.from({ length: count }, (_, index) => <Skeleton key={index} className="h-24 rounded-lg" />)}</div>;
}
