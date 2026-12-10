"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { type ApiPath, ApiError, apiRequest } from "@/services/api";

export function AccountCollection<Item>({
  title, path, empty, action, children,
}: {
  title: string;
  path: ApiPath;
  empty: string;
  action?: ReactNode;
  children: (items: Item[]) => ReactNode;
}) {
  const [items, setItems] = useState<Item[]>();
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    apiRequest<Item[]>(path, { signal: controller.signal, cache: "no-store" }).then(
      (data) => { if (!controller.signal.aborted) setItems(data); },
      (failure) => {
        if (!controller.signal.aborted) setError(
          failure instanceof ApiError && [401, 403].includes(failure.status)
            ? "Sign in to view this page." : "Your records could not be loaded.",
        );
      },
    );
    return () => controller.abort();
  }, [path]);

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <Link href="/account" className="text-sm font-semibold text-primary hover:underline">Back to account</Link>
      <h1 className="text-4xl font-bold tracking-tight">{title}</h1>
      {action}
      {error ? <p role="alert">{error}</p> : (
        items === undefined ? <p role="status">Loading…</p> : (
          items.length ? children(items) : <p className="rounded-md border border-border bg-surface p-5 text-muted-foreground">{empty}</p>
        )
      )}
    </div>
  );
}
