"use client";

import { useRouter } from "next/navigation";
import { useRef, useSyncExternalStore, useTransition, type FormEvent, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Drawer } from "@/components/ui/dialog";
import { icons } from "@/components/ui/icons";
import { Select } from "@/components/ui/select";

const desktopQuery = "(min-width: 1024px)";

function subscribe(listener: () => void) {
  const media = window.matchMedia(desktopQuery);
  media.addEventListener("change", listener);
  return () => media.removeEventListener("change", listener);
}

/** The filter form: beside the products on a computer, in a drawer on phones and tablets. */
export function CatalogFilters({ route, active, children }: {
  route: string;
  /** How many filters are on. */
  active: number;
  children: ReactNode;
}) {
  const desktop = useSyncExternalStore(subscribe, () => window.matchMedia(desktopQuery).matches, () => true);
  const panel = useRef<HTMLDialogElement>(null);
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  /** Without JavaScript the browser sends the form itself; here empty fields stay out of the address. */
  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = new URLSearchParams();
    for (const [key, value] of new FormData(event.currentTarget)) {
      if (typeof value === "string" && value.trim()) query.set(key, value.trim());
    }
    const text = query.toString();
    panel.current?.close();
    startTransition(() => router.push(text ? `${route}?${text}` : route));
  }

  const form = (
    <form action={route} onSubmit={apply} className="grid gap-4">
      {children}
      <Button type="submit" loading={pending}>Apply filters</Button>
    </form>
  );
  return (
    <>
      {/* The server cannot know the width, so it sends the button and the desktop panel, and CSS
          shows the right one: a phone's page used to jump when the open panel was replaced. */}
      <Button variant="outline" className="justify-self-start lg:hidden" onClick={() => panel.current?.showModal()}>
        <icons.filters size={16} aria-hidden="true" /> Filters{active > 0 && ` (${active})`}
      </Button>
      {desktop ? (
        <aside aria-label="Product filters" className="hidden rounded-lg border border-border bg-surface p-4 lg:block">
          <h2 className="mb-4 text-lg font-bold">Filters</h2>
          {form}
        </aside>
      ) : (
        <Drawer ref={panel} title="Filters" closeLabel="Close filters">{form}</Drawer>
      )}
    </>
  );
}

/** Goes to the new order as soon as one is chosen. */
export function CatalogSort({ value, options }: {
  value: string;
  options: { value: string; label: string; href: string }[];
}) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  return (
    <label className="flex items-center gap-2 text-sm text-muted-foreground">
      <span className="shrink-0 max-sm:sr-only">Sort by</span>
      <Select
        key={value} defaultValue={value} aria-busy={pending || undefined} className="w-48"
        onChange={(event) => {
          const chosen = options.find((option) => option.value === event.target.value);
          if (chosen) startTransition(() => router.push(chosen.href));
        }}
      >
        {options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
      </Select>
    </label>
  );
}
