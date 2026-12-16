"use client";

import { useCallback, useEffect, useState, type ReactNode } from "react";
import { AccountHeader } from "@/components/account/AccountHeader";
import { AccountShell } from "@/components/account/AccountShell";
import type { LucideIcon } from "@/components/ui/icons";
import { Loading, SkeletonRows } from "@/components/ui/skeleton";
import { EmptyState, ErrorState, SignInNeeded } from "@/components/ui/states";
import { type ApiPath, ApiError, apiRequest } from "@/services/api";

/** A page with one list of the customer's records, such as invoices. */
export function AccountCollection<Item>({ title, path, icon, empty, what, action, children }: {
  title: string;
  path: ApiPath;
  icon: LucideIcon;
  empty: string;
  /** Completes "Sign in to …". */
  what: string;
  action?: ReactNode;
  children: (items: Item[]) => ReactNode;
}) {
  const [items, setItems] = useState<Item[]>();
  const [problem, setProblem] = useState<"signIn" | "failed">();

  const load = useCallback((signal?: AbortSignal) => apiRequest<Item[]>(path, { signal, cache: "no-store" }).then(
    (data) => { if (!signal?.aborted) { setItems(data); setProblem(undefined); } },
    (failure) => {
      if (!signal?.aborted) setProblem(failure instanceof ApiError && [401, 403].includes(failure.status) ? "signIn" : "failed");
    },
  ), [path]);
  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  return (
    <AccountShell>
      <AccountHeader title={title} action={action} />
      {problem === "signIn" ? <SignInNeeded what={what} />
        : problem ? <ErrorState title="Your records could not be loaded" onRetry={() => void load()} />
          : items === undefined ? <Loading><SkeletonRows /></Loading>
            : items.length ? children(items) : <EmptyState icon={icon} title={empty} />}
    </AccountShell>
  );
}

/** The frame around the rows of a list. */
export const recordList = "divide-y divide-border rounded-lg border border-border bg-surface px-4 sm:px-6";
