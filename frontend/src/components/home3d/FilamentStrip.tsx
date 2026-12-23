"use client";

import Link from "next/link";
import type { CSSProperties } from "react";
import type { Storefront } from "@/services/storefront";

const ENOUGH = 12; // A half of the strip with this many items is wider than any screen.

/** The filaments on sale, moving past. It stops while the mouse or the keyboard is on it. */
export function FilamentStrip({ items }: { items: NonNullable<Storefront["filaments"]> }) {
  const copies = 2 * Math.ceil(ENOUGH / items.length);
  return (
    <section
      className="h3d-strip" aria-label="Filament types"
      // The browser scrolls a link into view when it gets the focus. Undo that afterwards.
      onBlur={(event) => { event.currentTarget.scrollLeft = 0; }}
    >
      <div className="h3d-strip-track">
        {Array.from({ length: copies }, (_, copy) => (
          // The copies only fill the strip: screen readers and the keyboard get the first list.
          <ul key={copy} aria-hidden={copy > 0 || undefined}>
            {items.map(({ label, href, hex }) => (
              <li key={label}>
                <Link href={href} tabIndex={copy > 0 ? -1 : undefined} prefetch={copy > 0 ? false : undefined}>
                  <span className="h3d-dot" style={hex ? { "--dot": hex } as CSSProperties : undefined} aria-hidden="true" />
                  {label}
                </Link>
              </li>
            ))}
          </ul>
        ))}
      </div>
    </section>
  );
}
