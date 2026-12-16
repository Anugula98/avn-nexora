import * as React from "react";
import { cn } from "@/lib/utils";

/** Scrolls inside its own box when it is wider than the screen. The box takes the focus, so the keyboard can scroll it. */
export function Table({ label, className, ...props }: React.ComponentProps<"table"> & { label: string }) {
  return (
    <div role="region" aria-label={label} tabIndex={0} className="overflow-x-auto rounded-lg border border-border bg-surface">
      <table
        className={cn(
          "w-full text-left text-sm [&_td]:px-4 [&_td]:py-3 [&_th]:px-4 [&_th]:py-3 [&_th]:font-semibold [&_thead]:bg-muted [&_tbody_tr:not(:first-child)]:border-t [&_tr]:border-border",
          className,
        )}
        {...props}
      />
    </div>
  );
}
