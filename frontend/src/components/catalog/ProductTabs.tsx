"use client";

import { Fragment, useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { icons } from "@/components/ui/icons";
import { useHydrated } from "@/hooks/useHydrated";

export interface ProductTab {
  /** Also the address of the section: a link to "#print-settings" opens it. */
  id: string;
  label: string;
  hint: string;
  icon: ReactNode;
  content: ReactNode;
}

/**
 * The product's details, one section open at a time. On a wide screen the buttons stand in a row
 * above the open section, on a phone each section opens under its own button. Every section is in
 * the page's HTML, so search engines read them all.
 */
export function ProductTabs({ items }: { items: ProductTab[] }) {
  const hydrated = useHydrated();
  const [open, setOpen] = useState<string | null>(items[0]?.id ?? null);

  useEffect(() => {
    function show(id: string) {
      if (!items.some((item) => item.id === id)) return;
      setOpen(id);
      requestAnimationFrame(() => document.getElementById(id)?.scrollIntoView?.());
    }
    const fromAddress = () => show(window.location.hash.slice(1));
    // A link to the section that is already in the address changes nothing there, so clicks count too.
    const fromLink = (event: MouseEvent) => {
      const link = event.target instanceof Element && event.target.closest('a[href^="#"]');
      if (link) show(link.getAttribute("href")!.slice(1));
    };
    const first = requestAnimationFrame(fromAddress);
    window.addEventListener("hashchange", fromAddress);
    document.addEventListener("click", fromLink);
    return () => {
      cancelAnimationFrame(first);
      window.removeEventListener("hashchange", fromAddress);
      document.removeEventListener("click", fromLink);
    };
  }, [items]);

  if (!items.length) return null;
  return (
    <div className="product-tabs" style={{ "--tabs": items.length } as CSSProperties}>
      {items.map(({ id, label, hint, icon, content }) => (
        <Fragment key={id}>
          <h2 className="product-tab">
            <button type="button" aria-expanded={open === id} aria-controls={id} disabled={!hydrated} onClick={() => setOpen(open === id ? null : id)}>
              <span className="text-primary">{icon}</span>
              <span className="min-w-0 flex-1">
                {label}
                <span className="product-tab-hint" aria-hidden="true">{hint}</span>
              </span>
              <icons.down size={20} className="product-tab-arrow" aria-hidden="true" />
            </button>
          </h2>
          <div id={id} hidden={open !== id} className="product-tab-panel">{content}</div>
        </Fragment>
      ))}
    </div>
  );
}
