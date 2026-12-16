import * as React from "react";
import { cn } from "@/lib/utils";

/** The look of every field: text box, dropdown and text area. 16px text stops iPhones zooming in. */
export const fieldClass =
  "w-full min-w-0 rounded-md border border-input bg-surface px-3 text-base text-foreground placeholder:text-muted-foreground aria-[invalid=true]:border-danger disabled:cursor-not-allowed disabled:opacity-60";

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, type, ...props }, ref) => (
  <input ref={ref} type={type} className={cn(fieldClass, "h-11 py-2", className)} {...props} />
));
Input.displayName = "Input";
