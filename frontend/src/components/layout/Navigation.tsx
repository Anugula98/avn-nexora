"use client";

import Link from "next/link";
import { useId, useRef, useState } from "react";
import { icons } from "@/components/ui/icons";
import type { StorefrontLink } from "@/services/storefront";

/**
 * The shop's links, in the bar under the header and in the mobile menu. A link with children has a
 * button beside it. Escape closes the open group and gives the focus back to its button.
 */
export function Navigation({ links, className, onNavigate }: {
  links: StorefrontLink[];
  className: string;
  onNavigate?: () => void;
}) {
  const base = useId();
  const nav = useRef<HTMLElement>(null);
  const [group, setGroup] = useState<string | null>(null);

  function leave() {
    setGroup(null);
    onNavigate?.();
  }

  return (
    <nav
      ref={nav} aria-label="Primary" className={className}
      onBlur={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setGroup(null); }}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || !group) return;
        event.preventDefault(); // the first Escape closes the group, not the mobile menu
        nav.current?.querySelector<HTMLButtonElement>('[aria-expanded="true"]')?.focus();
        setGroup(null);
      }}
    >
      <ul className="store-width store-nav-items">
        {links.map((item, index) => {
          const id = `${base}-${index}`;
          return (
            <li key={id} className="store-nav-item">
              <Link href={item.href} onClick={leave}>{item.label}</Link>
              {!!item.children?.length && (
                <>
                  <button
                    type="button" className="store-disclosure" aria-label={`${item.label} menu`}
                    aria-expanded={group === id} aria-controls={id}
                    onClick={() => setGroup(group === id ? null : id)}
                  >
                    <icons.down size={16} aria-hidden="true" />
                  </button>
                  <ul id={id} className="store-mega-menu" hidden={group !== id}>
                    {item.children.map((child) => (
                      <li key={child.href}>
                        <Link href={child.href} onClick={leave}>
                          <strong>{child.label}</strong>
                          {child.description && <span>{child.description}</span>}
                        </Link>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
