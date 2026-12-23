"use client";

import Link from "next/link";
import { useEffect, useId, useRef, useState, type PointerEvent } from "react";
import { icons } from "@/components/ui/icons";
import type { StorefrontLink } from "@/services/storefront";
import { hasCards, helpLink, listIcon, listLinks, viewAll } from "./menu";
import { MenuCard, faceMouse, reducedMotion } from "./MenuCard";

const OPEN_DELAY = 80; // a mouse that only passes over the bar opens nothing
const SWITCH_DELAY = 180; // the way from an item down to its panel may cross the next items
const CLOSE_DELAY = 250;

/**
 * The shop's links in the raised bar under the header. A link with children is a button that opens
 * a panel on hover, click, Enter or Space. The panels hang from the bar, not from their button, so
 * they are never wider than the page. Phones and tablets have MobileMenu instead.
 */
export function MenuBar({ links }: { links: StorefrontLink[] }) {
  const base = useId();
  const nav = useRef<HTMLElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const byHover = useRef(false);
  const [open, setOpen] = useState<string | null>(null);
  /** Where the button of a list panel starts, in pixels from the left end of the bar. */
  const [start, setStart] = useState(0);
  const [pictures, setPictures] = useState(false);
  const [turntables, setTurntables] = useState(false);

  useEffect(() => () => clearTimeout(timer.current), []);

  useEffect(() => {
    if (!open) return;
    function escape(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      clearTimeout(timer.current);
      const focused = document.activeElement;
      // A visitor who types in the search box while the mouse is on the menu stays there.
      if (!focused || focused === document.body || nav.current?.contains(focused)) {
        nav.current?.querySelector<HTMLButtonElement>('[aria-expanded="true"]')?.focus();
      }
      setOpen(null);
    }
    function outside(event: Event) {
      if (!nav.current?.contains(event.target as Node)) setOpen(null);
    }
    document.addEventListener("keydown", escape);
    document.addEventListener("click", outside);
    return () => {
      document.removeEventListener("keydown", escape);
      document.removeEventListener("click", outside);
    };
  }, [open]);

  function show(id: string | null, button?: HTMLElement) {
    clearTimeout(timer.current);
    if (button) setStart(button.offsetLeft);
    if (id) setPictures(true);
    setOpen(id);
  }

  function later(delay: number, action: () => void) {
    clearTimeout(timer.current);
    timer.current = setTimeout(action, delay);
  }

  function reach(event: PointerEvent) {
    if (event.pointerType !== "mouse") return;
    setPictures(true);
    if (!reducedMotion()) setTurntables(true);
  }

  function hover(event: PointerEvent<HTMLButtonElement>, id: string) {
    if (event.pointerType !== "mouse") return;
    if (open === id) return clearTimeout(timer.current);
    const button = event.currentTarget;
    later(open ? SWITCH_DELAY : OPEN_DELAY, () => { byHover.current = true; show(id, button); });
  }

  function leave(event: PointerEvent) {
    if (event.pointerType === "mouse") later(CLOSE_DELAY, () => setOpen(null));
  }

  const follow = () => show(null);

  return (
    <>
      {/* Over the darker page: a click there only closes the menu. Not in the nav, which the mouse must be able to leave. */}
      {open && <div className="menu-backdrop" onClick={() => show(null)} />}
      <nav
        ref={nav} aria-label="Primary" className="menu-nav" onPointerEnter={reach} onPointerLeave={leave}
        onBlur={(event) => {
          if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) show(null);
        }}
      >
        <ul className="menu-items">
          {links.map((item, index) => {
            const id = `${base}-${index}`;
            const expanded = open === id;
            if (!item.children?.length) {
              return (
                <li key={id}>
                  <Link href={item.href} className="menu-key" onClick={follow} onPointerEnter={leave}>{item.label}</Link>
                </li>
              );
            }
            const Panel = hasCards(item) ? CardPanel : ListPanel;
            return (
              <li key={id}>
                <button
                  type="button" className="menu-key" aria-label={`${item.label} menu`}
                  aria-expanded={expanded} aria-controls={id}
                  onPointerEnter={(event) => hover(event, id)}
                  onClick={(event) => {
                    // The mouse has just opened it: this click must not close it again.
                    const keep = expanded && byHover.current;
                    byHover.current = false;
                    show(expanded && !keep ? null : id, event.currentTarget);
                  }}
                >
                  {item.label}<icons.down size={16} aria-hidden="true" />
                </button>
                <div
                  id={id} hidden={!expanded} className="menu-panel" data-kind={hasCards(item) ? "cards" : "list"}
                  style={hasCards(item) ? undefined : { "--menu-start": `${start}px` } as React.CSSProperties}
                  onPointerEnter={() => clearTimeout(timer.current)}
                  onPointerMove={(event) => {
                    if (turntables && event.pointerType === "mouse" && !reducedMotion()) faceMouse(event.currentTarget, event.clientX);
                  }}
                >
                  <Panel item={item} pictures={pictures} turntables={turntables} onFollow={follow} />
                </div>
              </li>
            );
          })}
        </ul>
      </nav>
    </>
  );
}

interface PanelProps {
  item: StorefrontLink;
  pictures: boolean;
  turntables: boolean;
  onFollow: () => void;
}

function CardPanel({ item, pictures, turntables, onFollow }: PanelProps) {
  const cards = item.children ?? [];
  // Up to six in one row; more go to a second row of about the same length.
  const columns = cards.length > 6 ? Math.min(6, Math.ceil(cards.length / 2)) : cards.length;
  const help = helpLink(item);
  const all = viewAll(item);
  return (
    <>
      <ul className="menu-cards" style={{ "--menu-columns": columns } as React.CSSProperties}>
        {cards.map((card) => (
          <MenuCard key={card.href} item={card} pictures={pictures} turntable={turntables} onFollow={onFollow} />
        ))}
      </ul>
      <div className="menu-panel-end">
        <p>{help.question} <Link href={help.href} onClick={onFollow}>{help.label}</Link></p>
        <Link href={all.href} onClick={onFollow}>{all.label}</Link>
      </div>
    </>
  );
}

function ListPanel({ item, onFollow }: PanelProps) {
  const links = listLinks(item);
  return (
    <ul className="menu-list" data-long={links.length > 6 || undefined}>
      {links.map((link) => {
        const { icon: Icon, tint } = listIcon(link.href);
        return (
          <li key={link.href}>
            <Link href={link.href} onClick={onFollow}>
              <span className="menu-tile" data-tint={tint} aria-hidden="true"><Icon size={24} /></span>
              <span><strong>{link.label}</strong>{link.description && <span>{link.description}</span>}</span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
