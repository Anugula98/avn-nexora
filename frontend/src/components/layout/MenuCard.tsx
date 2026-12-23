"use client";

import Link from "next/link";
import { useRef, useState, type PointerEvent } from "react";
import { icons } from "@/components/ui/icons";
import type { StorefrontLink } from "@/services/storefront";

/** A turntable strip is one picture with 11 angles side by side. The sixth looks straight ahead. */
const ANGLES = 11;
const AHEAD = 5;

export const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Turns every card of the panel towards the mouse. It only moves pictures that are already there. */
export function faceMouse(panel: HTMLElement, mouseX: number) {
  const width = panel.clientWidth;
  for (const strip of panel.querySelectorAll<HTMLElement>("[data-strip]")) {
    const card = strip.closest("li")!.getBoundingClientRect();
    const side = Math.max(-1, Math.min(1, ((mouseX - card.left - card.width / 2) / width) * 2.2));
    const move = `translateX(${(-(AHEAD + Math.round(side * AHEAD)) * 100) / ANGLES}%)`;
    if (strip.style.transform !== move) strip.style.transform = move;
  }
}

/** One category in a menu panel: picture, name, description. The whole card is one link. */
export function MenuCard({ item, pictures, turntable, onFollow }: {
  item: StorefrontLink;
  /** False until the visitor reaches the menu, so that a page view downloads no menu pictures. */
  pictures: boolean;
  turntable: boolean;
  onFollow: () => void;
}) {
  const card = useRef<HTMLAnchorElement>(null);
  const [turns, setTurns] = useState(false);

  // The list item gets the mouse events: it stays in place while the card tilts.
  function tilt(event: PointerEvent<HTMLLIElement>) {
    if (event.pointerType !== "mouse" || !card.current || reducedMotion()) return;
    const box = event.currentTarget.getBoundingClientRect();
    const across = Math.max(0, Math.min(1, (event.clientX - box.left) / box.width));
    const down = Math.max(0, Math.min(1, (event.clientY - box.top) / box.height));
    card.current.style.transform =
      `perspective(900px) translateY(-6px) rotateX(${Math.round((0.5 - down) * 10)}deg) rotateY(${Math.round((across - 0.5) * 14)}deg)`;
    card.current.dataset.tilted = "";
  }
  function flat() {
    if (!card.current) return;
    card.current.style.transform = "";
    delete card.current.dataset.tilted;
  }

  return (
    <li onPointerMove={tilt} onPointerLeave={flat}>
      <Link ref={card} href={item.href} className="menu-card" onClick={() => { flat(); onFollow(); }}>
        {item.menu_image && (
          <span className="menu-model" data-turns={turns || undefined} aria-hidden="true">
            {/* Cloudinary sizes and compresses these; the next/image optimiser would repeat that. */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            {pictures && <img src={item.menu_image} alt="" width={440} height={396} className="menu-still" />}
            {turntable && item.menu_turntable && (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                data-strip src={item.menu_turntable} alt="" className="menu-strip"
                onLoad={() => setTurns(true)} onError={() => setTurns(false)}
              />
            )}
          </span>
        )}
        <span className="menu-card-text">
          <strong>{item.label}</strong>
          {item.description && <span>{item.description}</span>}
        </span>
        <span className="menu-card-go" aria-hidden="true">Shop now<icons.next size={16} /></span>
      </Link>
    </li>
  );
}
