import type { ReactNode } from "react";
import { formatDate } from "@/lib/date";
import { formatPrice } from "@/lib/price";

/** The band at the top of one order or quotation. */
export function RecordSummary({ kind, number, note, total, saved = 0, date, status }: {
  kind: string;
  number: string;
  note?: string;
  total?: string | null;
  saved?: number;
  date: string;
  status: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-8 gap-y-4 rounded-lg border border-border bg-surface p-4 sm:p-6">
      <div className="min-w-0">
        <h1 className="text-xl font-bold sm:text-2xl">{kind} <span className="inline-block break-all">{number}</span></h1>
        {note && <p className="text-muted-foreground">{note}</p>}
      </div>
      {total && (
        <div className="sm:border-l sm:border-input sm:pl-8">
          <p className="font-display text-xl font-bold tabular-nums">{formatPrice(total)}</p>
          {saved > 0 && <p className="font-semibold text-success">You saved {formatPrice(saved)}</p>}
        </div>
      )}
      {formatDate(date) && (
        <p className="text-muted-foreground sm:border-l sm:border-input sm:pl-8"><time dateTime={date}>{formatDate(date)}</time></p>
      )}
      <div aria-live="polite" className="sm:ml-auto">{status}</div>
    </div>
  );
}
