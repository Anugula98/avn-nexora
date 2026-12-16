import * as React from "react";
import { cn } from "@/lib/utils";

/** A checkbox with its label. The whole row is the click area. */
export function Checkbox({ className, children, ...props }: Omit<React.ComponentProps<"input">, "type">) {
  return (
    <label className={cn("flex min-h-11 cursor-pointer items-center gap-3 text-sm", className)}>
      <input type="checkbox" className="size-5 shrink-0 accent-primary" {...props} />
      <span>{children}</span>
    </label>
  );
}
