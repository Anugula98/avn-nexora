"use client";

import { useEffect, useState, type ReactNode, type RefObject } from "react";

/**
 * Price and "Add to cart" at the bottom of a phone, while the buttons on the page (`target`)
 * are off screen. Styles that make room for it: .buy-bar in globals.css.
 */
export function BuyBar({ target, children }: { target: RefObject<Element | null>; children: ReactNode }) {
  const [shown, setShown] = useState(false);

  useEffect(() => {
    if (!target.current || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver((entries) => setShown(!entries[entries.length - 1].isIntersecting));
    observer.observe(target.current);
    return () => observer.disconnect();
  }, [target]);

  if (!shown) return null;
  return (
    <div className="buy-bar fixed inset-x-0 bottom-0 z-30 border-t border-border bg-surface pb-[env(safe-area-inset-bottom)] lg:hidden">
      <div className="store-width flex items-center justify-between gap-3 py-3">{children}</div>
    </div>
  );
}
