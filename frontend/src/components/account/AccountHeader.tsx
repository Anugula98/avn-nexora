import type { ReactNode } from "react";
import { Breadcrumb } from "@/components/ui/breadcrumb";

/** The top of every page under "Account": the way back, the title, and one action. */
export function AccountHeader({ title, text, action }: { title: string; text?: string; action?: ReactNode }) {
  return (
    <div>
      <Breadcrumb items={[{ label: "Account", href: "/account" }, { label: title }]} />
      <div className="mt-1 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight md:text-4xl">{title}</h1>
          {text && <p className="mt-2 text-muted-foreground">{text}</p>}
        </div>
        {action}
      </div>
    </div>
  );
}
