"use client";

import Link from "next/link";
import { useId, useState } from "react";
import { icons } from "@/components/ui/icons";
import type { StorefrontLink } from "@/services/storefront";
import { hasCards, listLinks, viewAll } from "./menu";

/**
 * The shop's links in the phone and tablet menu. One group is open at a time. It shows still
 * pictures only, and downloads them when their group opens.
 */
export function MobileMenu({ links, onNavigate }: { links: StorefrontLink[]; onNavigate: () => void }) {
  const base = useId();
  const [group, setGroup] = useState<string | null>(null);

  return (
    <nav
      aria-label="Primary" className="menu-phone"
      onKeyDown={(event) => {
        if (event.key !== "Escape" || !group) return;
        event.preventDefault(); // the first Escape closes the group, not the whole menu
        event.currentTarget.querySelector<HTMLButtonElement>('[aria-expanded="true"]')?.focus();
        setGroup(null);
      }}
    >
      <ul>
        {links.map((item, index) => {
          const id = `${base}-${index}`;
          if (!item.children?.length) {
            return (
              <li key={id} className="menu-group">
                <Link href={item.href} onClick={onNavigate}>{item.label}<icons.right size={20} aria-hidden="true" /></Link>
              </li>
            );
          }
          const cards = hasCards(item);
          const rows = cards ? [...item.children, viewAll(item)] : listLinks(item);
          return (
            <li key={id} className="menu-group">
              <button
                type="button" aria-label={`${item.label} menu`} aria-expanded={group === id} aria-controls={id}
                onClick={() => setGroup(group === id ? null : id)}
              >
                {item.label}<icons.down size={20} aria-hidden="true" />
              </button>
              <ul id={id} hidden={group !== id}>
                {group === id && rows.map((row) => (
                  <li key={row.href}>
                    <Link href={row.href} onClick={onNavigate}>
                      {row.menu_image && (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img src={row.menu_image} alt="" width={440} height={396} />
                      )}
                      <span><strong>{row.label}</strong>{row.description && <span>{row.description}</span>}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
