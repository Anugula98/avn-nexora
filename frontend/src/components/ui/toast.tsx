"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { buttonVariants } from "./button";
import { icons } from "./icons";

interface ToastMessage {
  text: string;
  link?: { label: string; href: string };
  /** A second line, a picture and a main button make it a bigger card. */
  note?: string;
  picture?: ReactNode;
  action?: { label: string; href: string };
  /** Below the buttons; the message then stays longer. */
  more?: ReactNode;
  /** Not for screen readers: the page itself says the same. */
  quiet?: boolean;
}

const EVENT = "avn-toast";
const SHOWN_MS = 6000;
const SHOWN_WITH_MORE_MS = 12000;

/** A short confirmation, such as "Added to cart". Errors stay on the page: use Alert for them. */
export function toast(message: ToastMessage) {
  window.dispatchEvent(new CustomEvent<ToastMessage>(EVENT, { detail: message }));
}

/** Shows one message at a time. It is in the layout once. */
export function Toaster() {
  const [shown, setShown] = useState<(ToastMessage & { key: number }) | null>(null);
  const [held, setHeld] = useState(false);

  useEffect(() => {
    let key = 0;
    const show = (event: Event) => setShown({ ...(event as CustomEvent<ToastMessage>).detail, key: ++key });
    window.addEventListener(EVENT, show);
    return () => window.removeEventListener(EVENT, show);
  }, []);

  // It waits while the pointer or the keyboard focus is on it.
  useEffect(() => {
    if (!shown || held) return;
    const timer = setTimeout(() => setShown(null), shown.more ? SHOWN_WITH_MORE_MS : SHOWN_MS);
    return () => clearTimeout(timer);
  }, [shown, held]);

  function close() {
    setShown(null);
    setHeld(false);
  }

  return (
    // Not role="status": this box is on every page, and a page's own status message uses that role.
    <div aria-live={shown?.quiet ? "off" : "polite"} aria-atomic="true" className="toaster pointer-events-none fixed inset-x-4 bottom-4 z-50 flex justify-center sm:justify-end">
      {shown && (
        <div
          key={shown.key}
          onPointerEnter={() => setHeld(true)} onPointerLeave={() => setHeld(false)}
          onFocus={() => setHeld(true)} onBlur={() => setHeld(false)}
          className="toast pointer-events-auto w-full max-w-md rounded-xl border border-border bg-surface p-2 pl-4 text-sm shadow-lg"
        >
          <div className="flex items-center gap-3">
            {shown.picture}
            <div className="min-w-0 flex-1 py-2">
              <p className="flex items-start gap-2 break-words font-semibold">
                <icons.done size={20} className="shrink-0 text-success" aria-hidden="true" />
                <span className="min-w-0">{shown.text}</span>
              </p>
              {shown.note && <p className="mt-1 text-muted-foreground">{shown.note}</p>}
            </div>
            {shown.link && !shown.action && (
              <Link href={shown.link.href} onClick={close} className="shrink-0 py-3 font-semibold text-primary underline">{shown.link.label}</Link>
            )}
            <button type="button" aria-label="Dismiss message" onClick={close} className={buttonVariants({ variant: "ghost", size: "icon", className: "shrink-0 self-start" })}>
              <icons.close size={16} aria-hidden="true" />
            </button>
          </div>
          {shown.action && (
            <div className="grid grid-cols-2 gap-3 pb-2 pr-2 pt-3">
              {shown.link && <Link href={shown.link.href} onClick={close} className={buttonVariants({ variant: "outline" })}>{shown.link.label}</Link>}
              <Link href={shown.action.href} onClick={close} className={buttonVariants({ variant: "cart" })}>{shown.action.label}</Link>
            </div>
          )}
          {shown.more}
        </div>
      )}
    </div>
  );
}
