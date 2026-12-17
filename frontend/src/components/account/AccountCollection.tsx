"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";
import type { LucideIcon } from "@/components/ui/icons";
import { Loading, SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState, SignInNeeded } from "@/components/ui/states";
import { usePolling } from "@/hooks/usePolling";
import { ACCOUNT_POLL_MS } from "@/lib/accountRecords";
import { type ApiPath, ApiError, apiRequest } from "@/services/api";
import { AccountHeader } from "./AccountHeader";
import { AccountShell } from "./AccountShell";
import { FilterChips, groupByStatus } from "./FilterChips";
import { LiveNote } from "./LiveNote";

/** A page with one list of the customer's records, such as orders or invoices. */
export function AccountCollection<Item>({ title, text, path, icon, empty, emptyText, emptyAction, what, guests, action, filter, isOpen, children }: {
  title: string;
  text?: string;
  path: ApiPath;
  icon: LucideIcon;
  empty: string;
  emptyText?: string;
  emptyAction?: ReactNode;
  /** Completes "Sign in to …". */
  what: string;
  /** Shown below the sign-in box. */
  guests?: ReactNode;
  action?: ReactNode;
  /** Puts filter buttons above the list. */
  filter?: { label: string; groups: { name: string; statuses: string[] }[] };
  /** True for a record that can still change by itself. The page then reads the list again. */
  isOpen?: (item: Item) => boolean;
  /** One RecordCard. */
  children: (item: Item) => ReactNode;
}) {
  const [items, setItems] = useState<Item[]>();
  const [problem, setProblem] = useState<"signIn" | "failed">();
  const [chosen, setChosen] = useState("All");

  const read = useCallback((signal?: AbortSignal) => apiRequest<Item[]>(path, { signal, cache: "no-store" }).then((latest) => {
    if (!signal?.aborted) { setItems(latest); setProblem(undefined); }
  }), [path]);
  const load = useCallback((signal?: AbortSignal) => read(signal).catch((failure) => {
    if (!signal?.aborted) setProblem(failure instanceof ApiError && [401, 403].includes(failure.status) ? "signIn" : "failed");
  }), [read]);
  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  const live = !!isOpen && !!items?.some(isOpen);
  usePolling(read, live, false, ACCOUNT_POLL_MS);

  // The chosen group can become empty while the page is open.
  const groups = filter ? groupByStatus((items ?? []) as (Item & { status: string })[], filter.groups) : [];
  const group = groups.find(({ name }) => name === chosen) ?? groups[0];
  return (
    <AccountShell>
      <AccountHeader title={title} text={text} action={action} />
      {!items ? (
        problem === "signIn" ? <><SignInNeeded what={what} />{guests}</>
          : problem ? <ErrorState title="Your records could not be loaded" onRetry={() => void load()} />
            : <Loading><SkeletonRows /></Loading>
      ) : !items.length ? <EmptyState icon={icon} title={empty} text={emptyText}>{emptyAction}</EmptyState> : (
        <>
          {(filter || live) && (
            <div className="flex flex-wrap items-center justify-between gap-4">
              {filter && <FilterChips label={filter.label} groups={groups} chosen={group.name} onChoose={setChosen} />}
              {live && <LiveNote />}
            </div>
          )}
          <ul aria-label={title} className="space-y-4">{(group?.items ?? items).map(children)}</ul>
        </>
      )}
    </AccountShell>
  );
}
