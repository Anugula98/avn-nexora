"use client";

import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { Drawer } from "@/components/ui/dialog";
import { icons } from "@/components/ui/icons";
import { useHydrated } from "@/hooks/useHydrated";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { CART_CHANGED, getCartBadges } from "@/services/catalog";
import type { StorefrontLink } from "@/services/storefront";
import { StoreSearch } from "./StoreSearch";
import { MiniCart } from "./MiniCart";
import { Navigation } from "./Navigation";
import { useTheme } from "./ThemeProvider";

const standardNavigation: StorefrontLink[] = [
  { label: "Shop", href: "/shop" },
  { label: "Custom 3D Printing", href: "/custom-print" },
  // "Personalised Products" (/personalised) returns once it has a price and payment (PROD-099).
  { label: "Corporate Orders", href: "/b2b" },
  { label: "Compare", href: "/compare" },
  { label: "My Quotes", href: "/quotes" },
  { label: "About", href: "/about" },
  { label: "Support", href: "/support" },
];

export function Header({
  navigation, announcement,
}: {
  navigation?: StorefrontLink[];
  announcement?: StorefrontLink;
}) {
  const { theme, toggleTheme } = useTheme();
  const hydrated = useHydrated(); // a click before this would be lost
  const [mobile, setMobile] = useState(false);
  const [badges, setBadges] = useState<Awaited<ReturnType<typeof getCartBadges>>>();
  const pathname = usePathname();
  const menu = useRef<HTMLDialogElement>(null);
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

  const closeMenu = () => menu.current?.close();
  const ThemeIcon = theme === "dark" ? icons.light : icons.dark;
  const themeLabel = theme === "dark" ? "Switch to light theme" : "Switch to dark theme";

  return (
    <header className="store-header">
      {announcement && (
        <div className="store-announcement">
          <Link href={announcement.href}>{announcement.label}<icons.next size={16} aria-hidden="true" /></Link>
        </div>
      )}
      <div className="store-masthead store-width">
        <Link href="/" className="store-brand">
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
          <button type="button" className="store-icon store-theme" onClick={toggleTheme} aria-label={themeLabel}>
            <ThemeIcon size={20} aria-hidden="true" />
          </button>
          <button
            type="button" className="store-icon store-nav-toggle" disabled={!hydrated}
            aria-label="Toggle navigation" aria-haspopup="dialog" aria-expanded={mobile}
            onClick={() => { setMobile(true); menu.current?.showModal(); }}
          >
            <icons.menu size={20} aria-hidden="true" />
          </button>
        </div>
      </div>
      <Navigation links={links} className="store-navigation" />
      <Drawer ref={menu} title="Menu" closeLabel="Close menu" onClose={() => setMobile(false)}>
        {mobile && (
          <>
            <Navigation links={links} className="store-menu" onNavigate={closeMenu} />
            <div className="mt-6 grid gap-3">
              <Link href="/login" onClick={closeMenu} className={buttonVariants({ size: "lg" })}>Sign In</Link>
              <button type="button" onClick={toggleTheme} className={buttonVariants({ variant: "outline", size: "lg" })}>
                <ThemeIcon size={20} aria-hidden="true" />{themeLabel}
              </button>
            </div>
          </>
        )}
      </Drawer>
    </header>
  );
}
