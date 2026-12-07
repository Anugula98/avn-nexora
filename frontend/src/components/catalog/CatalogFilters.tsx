"use client";

import { useRef, useSyncExternalStore, type ReactNode } from "react";
import { SlidersHorizontal, X } from "lucide-react";

const desktopQuery = "(min-width: 1024px)";

function subscribe(listener: () => void) {
  const media = window.matchMedia(desktopQuery);
  media.addEventListener("change", listener);
  return () => media.removeEventListener("change", listener);
}

export function CatalogFilters({ children }: { children: ReactNode }) {
  const desktop = useSyncExternalStore(subscribe, () => window.matchMedia(desktopQuery).matches, () => true);
  const panel = useRef<HTMLDialogElement>(null);
  if (desktop) {
    return (
      <aside aria-label="Product filters" className="rounded-md border border-border bg-surface">
        <p className="px-4 py-3 font-semibold">Filters</p>
        {children}
      </aside>
    );
  }
  return (
    <>
      <button type="button" className="store-button store-button-secondary justify-self-start" onClick={() => panel.current?.showModal()}>
        <SlidersHorizontal size={16} aria-hidden="true" /> Filters
      </button>
      <dialog ref={panel} className="store-drawer" aria-labelledby="catalog-filters">
        <div className="flex items-center justify-between gap-3 pb-3">
          <h2 id="catalog-filters" className="text-xl font-bold">Filters</h2>
          <form method="dialog">
            <button className="store-icon" aria-label="Close filters"><X size={18} aria-hidden="true" /></button>
          </form>
        </div>
        {children}
      </dialog>
    </>
  );
}
