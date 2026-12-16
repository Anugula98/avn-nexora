import type { ReactNode } from "react";
import { Card } from "@/components/ui/card";
import { icons, type LucideIcon } from "@/components/ui/icons";

/** The box in the middle of the sign-in, register and password pages. */
export function AuthCard({ title, text, icon: Icon = icons.account, children, footer }: {
  title: string;
  text: string;
  icon?: LucideIcon;
  children: ReactNode;
  /** Links to the other sign-in pages. */
  footer?: ReactNode;
}) {
  return (
    <div className="mx-auto max-w-md py-4 md:py-10">
      <Card className="space-y-6 sm:p-8">
        <div>
          <span className="grid size-12 place-items-center rounded-lg bg-muted text-primary"><Icon size={24} aria-hidden="true" /></span>
          <h1 className="mt-4 text-3xl font-bold tracking-tight">{title}</h1>
          <p className="mt-2 text-muted-foreground">{text}</p>
        </div>
        {children}
        {footer && <div className="flex flex-wrap items-center justify-between gap-x-4 border-t border-border pt-3 text-sm text-muted-foreground">{footer}</div>}
      </Card>
    </div>
  );
}

/** For a text link with a touch area of 44px. */
export const textLink = "inline-flex min-h-11 items-center font-semibold text-primary hover:underline";
