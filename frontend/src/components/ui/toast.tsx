"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { buttonVariants } from "./button";
import { icons } from "./icons";

interface ToastMessage { text: string; link?: { label: string; href: string } }

const EVENT = "avn-toast";
const SHOWN_MS = 6000;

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
    const timer = setTimeout(() => setShown(null), SHOWN_MS);
    return () => clearTimeout(timer);
  }, [shown, held]);

  function close() {
    setShown(null);
    setHeld(false);
  }

  return (
    // Not role="status": this box is on every page, and a page's own status message uses that role.
    <div aria-live="polite" aria-atomic="true" className="toaster pointer-events-none fixed inset-x-4 bottom-4 z-50 flex justify-center sm:justify-end">
      {shown && (
        <div
          key={shown.key}
          onPointerEnter={() => setHeld(true)} onPointerLeave={() => setHeld(false)}
          onFocus={() => setHeld(true)} onBlur={() => setHeld(false)}
          className="pointer-events-auto flex max-w-md items-center gap-3 rounded-lg border border-border bg-surface py-1 pl-4 pr-1 text-sm shadow-lg"
        >
          <icons.done size={20} className="shrink-0 text-success" aria-hidden="true" />
          <p className="py-2">{shown.text}</p>
          {shown.link && (
            <Link href={shown.link.href} onClick={close} className="shrink-0 py-3 font-semibold text-primary underline">{shown.link.label}</Link>
          )}
          <button type="button" aria-label="Dismiss message" onClick={close} className={buttonVariants({ variant: "ghost", size: "icon" })}>
            <icons.close size={16} aria-hidden="true" />
          </button>
        </div>
      )}
    </div>
  );
}
