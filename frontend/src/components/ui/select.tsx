import * as React from "react";
import { cn } from "@/lib/utils";
import { icons } from "./icons";
import { fieldClass } from "./input";

/** A native dropdown, so phones show their own picker. `className` sizes the box around it. */
export function Select({ className, children, ...props }: React.ComponentProps<"select">) {
  return (
    <span className={cn("relative block w-full min-w-0", className)}>
      <select className={cn(fieldClass, "h-11 appearance-none truncate py-2 pr-10")} {...props}>{children}</select>
      <icons.down size={16} aria-hidden="true" className="pointer-events-none absolute right-3 top-3.5 text-muted-foreground" />
    </span>
  );
}
