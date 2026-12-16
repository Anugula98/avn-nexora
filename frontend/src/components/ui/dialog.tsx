"use client";

import type { ReactNode, RefObject } from "react";
import { cn } from "@/lib/utils";
import { buttonVariants } from "./button";
import { icons } from "./icons";

interface DialogProps {
  /** Open it with `ref.current?.showModal()`, close it with `ref.current?.close()`. */
  ref: RefObject<HTMLDialogElement | null>;
  title: ReactNode;
  /** The name for screen readers, when the title is not plain text. */
  label?: string;
  closeLabel?: string;
  onClose?: () => void;
  className?: string;
  children: ReactNode;
}

/**
 * The browser's own dialog element: it keeps the focus inside, closes on Escape and gives the
 * focus back to the button that opened it. A click outside also closes it.
 */
function Dialog({ ref, title, label, closeLabel = "Close", onClose, className, children }: DialogProps) {
  return (
    <dialog
      ref={ref} className={className} onClose={onClose}
      aria-label={label ?? (typeof title === "string" ? title : undefined)}
      onClick={(event) => { if (event.target === event.currentTarget) event.currentTarget.close(); }}
    >
      <div className="p-4 sm:p-6">
        <div className="mb-4 flex items-center justify-between gap-4">
          {typeof title === "string" ? <h2 className="text-xl font-bold">{title}</h2> : title}
          <form method="dialog">
            <button aria-label={closeLabel} className={buttonVariants({ variant: "ghost", size: "icon" })}>
              <icons.close size={20} aria-hidden="true" />
            </button>
          </form>
        </div>
        {children}
      </div>
    </dialog>
  );
}

/** A box in the middle of the screen. */
export function Modal({ className, ...props }: DialogProps) {
  return <Dialog {...props} className={cn("store-dialog !p-0", className)} />;
}

/** A panel from the right: the cart, the filters, the mobile menu. */
export function Drawer({ className, ...props }: DialogProps) {
  return <Dialog {...props} className={cn("store-drawer !p-0", className)} />;
}
