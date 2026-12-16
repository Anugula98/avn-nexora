import type { ReactNode } from "react";

/** The title at the top of a page, with one line of text and an optional action. */
export function PageHeader({ title, text, action }: { title: string; text?: string; action?: ReactNode }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-3xl font-bold tracking-tight md:text-4xl">{title}</h1>
        {text && <p className="mt-2 max-w-prose text-muted-foreground">{text}</p>}
      </div>
      {action}
    </header>
  );
}
