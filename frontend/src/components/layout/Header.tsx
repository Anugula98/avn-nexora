"use client";

import Link from "next/link";
import { icons } from "@/components/ui/icons";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { CART_CHANGED, getCartBadges } from "@/services/catalog";
import type { StorefrontLink } from "@/services/storefront";
import { StoreSearch } from "./StoreSearch";
import { MiniCart } from "./MiniCart";
import { useTheme } from "./ThemeProvider";

const standardNavigation: StorefrontLink[] = [
  { label: "Shop", href: "/shop" },
  { label: "Custom 3D Printing", href: "/custom-print" },
  { label: "Personalised Products", href: "/personalised" },
  { label: "Corporate Orders", href: "/b2b" },
  { label: "Compare", href: "/compare" },
  { label: "My Quotes", href: "/quotes" },
  { label: "Support", href: "/support" },
];

export function Header({
  navigation, announcement,
}: {
  navigation?: StorefrontLink[];
  announcement?: StorefrontLink;
}) {
  const { theme, toggleTheme } = useTheme();
  const [mobile, setMobile] = useState(false);
  const [group, setGroup] = useState<string | null>(null);
  const [badges, setBadges] = useState<Awaited<ReturnType<typeof getCartBadges>>>();
  const pathname = usePathname();
  const mobileToggle = useRef<HTMLButtonElement>(null);
  const nav = useRef<HTMLElement>(null);
  const links = navigation?.length ? navigation : standardNavigation;

  useEffect(() => {
    let controller: AbortController | undefined;
    function refresh() {
      controller?.abort();
      controller = new AbortController();
      const signal = controller.signal;
      getCartBadges(signal).then(
        (result) => { if (!signal.aborted) setBadges(result); },
        () => { if (!signal.aborted) setBadges(undefined); },
      );
    }
    refresh();
    window.addEventListener(CART_CHANGED, refresh);
    return () => {
      controller?.abort();
      window.removeEventListener(CART_CHANGED, refresh);
    };
  }, [pathname]);

  function closeNavigation() {
    setMobile(false);
    setGroup(null);
  }

  return (
    <header className="store-header" onKeyDown={(event) => {
      if (event.key !== "Escape") return;
      if (group) {
        nav.current?.querySelector<HTMLButtonElement>('[aria-expanded="true"]')?.focus();
        setGroup(null);
      } else if (mobile) {
        closeNavigation();
        mobileToggle.current?.focus();
      }
    }}>
      {announcement && (
        <div className="store-announcement">
          <Link href={announcement.href}>{announcement.label}<icons.next size={16} aria-hidden="true" /></Link>
        </div>
      )}
      <div className="store-masthead store-width">
        <Link href="/" className="store-brand" onClick={closeNavigation}>
          <span className="store-brand-mark"><icons.logo size={24} aria-hidden="true" /></span>
          <span>AVN <strong>Nexora</strong></span>
        </Link>
        <StoreSearch />
        <div className="store-actions">
          <Link href="/account" aria-label="Account" className="store-icon"><icons.account size={20} aria-hidden="true" /></Link>
          <Link href="/wishlist" aria-label={badges?.wishlist_count ? `Wishlist, ${badges.wishlist_count} items` : "Wishlist"} className="store-icon">
            <icons.wishlist size={20} aria-hidden="true" />
            {!!badges?.wishlist_count && <span className="store-count" aria-hidden="true">{badges.wishlist_count}</span>}
          </Link>
          <MiniCart count={badges?.cart_count} />
          <button
            type="button" className="store-icon" onClick={toggleTheme}
            aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
          >
            {theme === "dark" ? <icons.light size={20} aria-hidden="true" /> : <icons.dark size={20} aria-hidden="true" />}
          </button>
          <button
            type="button" className="store-icon store-nav-toggle" ref={mobileToggle}
            aria-label="Toggle navigation" aria-controls="store-navigation" aria-expanded={mobile}
            onClick={() => { setMobile(!mobile); setGroup(null); }}
          >
            <icons.menu size={20} aria-hidden="true" />
          </button>
        </div>
      </div>
      <nav
        ref={nav} id="store-navigation" aria-label="Primary"
        className="store-navigation" data-expanded={mobile}
        onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) setGroup(null);
        }}
      >
        <ul className="store-width store-nav-items">
          {links.map((item, index) => {
            const id = `store-menu-${index}`;
            return (
              <li key={id} className="store-nav-item">
                <Link href={item.href} onClick={closeNavigation}>{item.label}</Link>
                {item.children && item.children.length > 0 && (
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
                          <Link href={child.href} onClick={closeNavigation}>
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
          <li className="store-nav-item store-mobile-account"><Link href="/login" onClick={closeNavigation}>Sign In</Link></li>
        </ul>
      </nav>
    </header>
  );
}
