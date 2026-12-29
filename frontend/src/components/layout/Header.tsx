"use client";

import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { Drawer } from "@/components/ui/dialog";
import { icons } from "@/components/ui/icons";
import { useHydrated } from "@/hooks/useHydrated";
import { useOrderingPaused } from "@/hooks/useOrderingPaused";
import { ORDERING_PAUSED_MESSAGE } from "@/lib/ordering";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { CART_CHANGED, getCartBadges } from "@/services/catalog";
import type { StorefrontLink } from "@/services/storefront";
import { AnnouncementBar } from "@/components/banners/AnnouncementBar";
import { Brand } from "./Brand";
import { CheckoutHeader } from "./CheckoutHeader";
import { StoreSearch } from "./StoreSearch";
import { MiniCart } from "./MiniCart";
import { MenuBar } from "./MenuBar";
import { MobileMenu } from "./MobileMenu";
import { tidyMenu } from "./menu";
import { useTheme } from "./ThemeProvider";
import { signInHref } from "@/lib/safeNext";

const standardNavigation: StorefrontLink[] = [
  { label: "Home", href: "/" },
  { label: "Shop", href: "/shop" },
  { label: "Services", href: "/services", children: [
    { label: "Custom 3D Printing", href: "/custom-print" },
    { label: "Corporate Orders", href: "/b2b" },
  ] },
  // "Personalised Products" (/personalised) returns once it has a price and payment (PROD-099).
  { label: "My Quotes", href: "/quotes" },
  { label: "About", href: "/about" },
  { label: "Support", href: "/support" },
];

export function Header({
  navigation, announcement, productTypes,
}: {
  navigation?: StorefrontLink[];
  announcement?: StorefrontLink;
  /** The kinds of product on sale: the search box names them. */
  productTypes?: string[];
}) {
  const { theme, toggleTheme } = useTheme();
  const hydrated = useHydrated(); // a click before this would be lost
  const [mobile, setMobile] = useState(false);
  const [badges, setBadges] = useState<Awaited<ReturnType<typeof getCartBadges>>>();
  const orderingPaused = useOrderingPaused();
  const pathname = usePathname();
  const menu = useRef<HTMLDialogElement>(null);
  const links = tidyMenu(navigation?.length ? navigation : standardNavigation);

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

  if (pathname === "/checkout" && !orderingPaused) return <CheckoutHeader />;
  return (
    <header className="store-header">
      {orderingPaused && <div role="status"><AnnouncementBar item={{ label: ORDERING_PAUSED_MESSAGE, href: "" }} /></div>}
      {announcement && <AnnouncementBar item={announcement} />}
      <Streaks />
      <div className="store-masthead store-width">
        <Brand mark />
        <StoreSearch productTypes={productTypes} />
        <div className="store-actions">
          <Link href="/account" aria-label="Account" className="store-icon store-wide"><icons.account size={20} aria-hidden="true" /></Link>
          <Link href="/wishlist" aria-label={badges?.wishlist_count ? `Wishlist, ${badges.wishlist_count} items` : "Wishlist"} className="store-icon store-wide">
            <icons.wishlist size={20} aria-hidden="true" />
            {!!badges?.wishlist_count && <span className="store-count" aria-hidden="true">{badges.wishlist_count}</span>}
          </Link>
          <MiniCart count={badges?.cart_count} />
          <button type="button" className="store-icon store-wide" onClick={toggleTheme} aria-label={themeLabel}>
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
      <div className="store-nav-row store-width">
        <div className="menu-bar">
          <MenuBar links={links} />
        </div>
      </div>
      <Drawer ref={menu} title="Menu" className="menu-drawer" closeLabel="Close menu" onClose={() => setMobile(false)}>
        {mobile && (
          <>
            <StoreSearch productTypes={productTypes} onNavigate={closeMenu} />
            <MobileMenu links={links} onNavigate={closeMenu} />
            <div className="mt-6 grid gap-3">
              <div className="grid grid-cols-2 gap-3">
                <Link href="/account" onClick={closeMenu} className={buttonVariants({ variant: "outline", size: "lg" })}>
                  <icons.account size={20} aria-hidden="true" />Account
                </Link>
                <Link href="/wishlist" onClick={closeMenu} className={buttonVariants({ variant: "outline", size: "lg" })}>
                  <icons.wishlist size={20} aria-hidden="true" />Wishlist{!!badges?.wishlist_count && ` (${badges.wishlist_count})`}
                </Link>
              </div>
              {badges?.authenticated === false && (
                <Link href={signInHref(pathname)} onClick={closeMenu} className={buttonVariants({ size: "lg" })}>Sign In</Link>
              )}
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

/** Thin light streaks behind the slogan. */
function Streaks() {
  return (
    <div className="store-streaks" aria-hidden="true">
      <svg viewBox="0 0 620 130" preserveAspectRatio="none">
        <defs>
          <linearGradient id="header-streaks" x1="0" x2="1">
            <stop offset="0" stopColor="#7a2cff" stopOpacity="0" />
            <stop offset=".5" stopColor="#2f7bff" /><stop offset="1" stopColor="#a03cff" />
          </linearGradient>
        </defs>
        <g fill="none" stroke="url(#header-streaks)">
          <path d="M0 128C160 60 260 150 400 92S560 30 620 4" strokeWidth="2" opacity=".8" />
          <path d="M20 130C180 78 280 150 420 104S570 50 620 26" strokeWidth="9" opacity=".2" />
          <path d="M90 130C230 100 330 146 450 116S580 76 620 58" strokeWidth="1.5" opacity=".7" />
        </g>
      </svg>
    </div>
  );
}
