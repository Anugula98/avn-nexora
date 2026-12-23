import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";
import { icons } from "./icons";

/** Every size is at least 44px high. Keyboard focus is drawn by :focus-visible in globals.css. */
export const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 rounded-button text-center text-sm font-semibold transition-colors disabled:pointer-events-none disabled:opacity-60",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:brightness-90",
        outline: "border border-input bg-surface text-foreground hover:bg-muted",
        /** Adds to the cart. */
        cart: "bg-cart text-[color:var(--cart-text)] font-bold hover:brightness-110",
        /** Buys at once. */
        buy: "bg-buy text-white font-bold hover:brightness-110",
        /** A quieter choice in the accent colour. */
        accent: "border border-primary bg-transparent text-primary hover:bg-muted",
        ghost: "text-foreground hover:bg-muted",
        destructive: "bg-danger text-danger-foreground hover:brightness-90",
      },
      size: {
        default: "min-h-11 px-5 py-2",
        sm: "min-h-11 px-3 py-2",
        lg: "min-h-12 px-6 py-2 text-base",
        icon: "size-11 shrink-0", // needs an aria-label
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  /** Shows a spinner and blocks another click. Change the text too, for example to "Saving…". */
  loading?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, loading = false, disabled, children, ...props }, ref) => (
    <button
      ref={ref} className={cn(buttonVariants({ variant, size, className }))}
      disabled={disabled || loading} aria-busy={loading || undefined} {...props}
    >
      {loading && <icons.loading size={16} className="animate-spin" aria-hidden="true" />}
      {children}
    </button>
  )
);
Button.displayName = "Button";
