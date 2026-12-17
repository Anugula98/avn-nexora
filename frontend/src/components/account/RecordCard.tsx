import type { ReactNode } from "react";
import Link from "next/link";
import { icons } from "@/components/ui/icons";
import { formatDate } from "@/lib/date";

/** One record in a list of the account, such as an order or an invoice. With `href` the whole card is a link. */
export function RecordCard({ label, title, href, status, date, picture, action, footer, children }: {
  /** The name for screen readers. */
  label: string;
  title: string;
  href?: string;
  status?: ReactNode;
  date?: string;
  picture: ReactNode;
  /** A button at the end of the card. */
  action?: ReactNode;
  /** More about the record, below a line. */
  footer?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <li>
      <div role="group" aria-label={label} className="relative rounded-lg border border-border bg-surface p-4 has-[a.card-link]:hover:border-primary sm:p-6">
        {(status || date) && (
          <div className="mb-4 flex flex-wrap items-center gap-x-4 gap-y-2">
            {status && <span aria-live="polite">{status}</span>}
            {formatDate(date) && <time dateTime={date} className="text-sm text-muted-foreground">{formatDate(date)}</time>}
          </div>
        )}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
          <div className="flex min-w-0 flex-1 items-center gap-4">
            {picture}
            <div className="min-w-0 flex-1 space-y-1">
              {href
                ? <Link href={href} className="card-link inline-block break-words font-semibold text-primary after:absolute after:inset-0 after:rounded-lg">{title}</Link>
                : <p className="break-words font-semibold">{title}</p>}
              {children}
            </div>
            {href && <icons.right size={20} className="shrink-0 text-muted-foreground" aria-hidden="true" />}
          </div>
          {action}
        </div>
        {footer && <div className="mt-6 border-t border-border pt-6">{footer}</div>}
      </div>
    </li>
  );
}
