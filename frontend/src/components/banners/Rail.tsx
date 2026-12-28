"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { icons } from "@/components/ui/icons";
import { useReducedMotion } from "@/hooks/useReducedMotion";
import "./banners.css";

/**
 * For a list that scrolls sideways: the ref and scroll handler of the list, and buttons that move
 * it, for people with a mouse. The buttons are there only while the list is wider than its place.
 */
export function useRail(name: string) {
  const list = useRef<HTMLUListElement>(null);
  const calm = useReducedMotion();
  const [ends, setEnds] = useState({ start: true, end: true });

  const measure = useCallback(() => {
    const element = list.current;
    if (!element) return;
    const start = element.scrollLeft <= 2;
    const end = element.scrollLeft + element.clientWidth >= element.scrollWidth - 2;
    setEnds((now) => (now.start === start && now.end === end ? now : { start, end }));
  }, []);
  useEffect(() => {
    const element = list.current;
    if (!element || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, [measure]);

  /** For after a change of the items: back to the first one. */
  const reset = useCallback(() => {
    if (list.current) list.current.scrollLeft = 0;
    measure();
  }, [measure]);

  /** Moves by the number of whole items that fit. */
  function move(direction: 1 | -1) {
    const element = list.current;
    const item = element?.firstElementChild;
    if (!element || !item) return;
    const step = item.getBoundingClientRect().width + (parseFloat(getComputedStyle(element).columnGap) || 0);
    const whole = Math.max(1, Math.floor((element.clientWidth + 2) / step)) * step;
    element.scrollBy({ left: direction * whole, behavior: calm ? "auto" : "smooth" });
  }

  const arrows = !(ends.start && ends.end) && (
    <div className="rail-arrows">
      {/* aria-disabled, not disabled: the button would lose the focus at the end of the list. */}
      <button type="button" aria-label={`Previous ${name}`} aria-disabled={ends.start} onClick={() => move(-1)}>
        <icons.left size={20} aria-hidden="true" />
      </button>
      <button type="button" aria-label={`Next ${name}`} aria-disabled={ends.end} onClick={() => move(1)}>
        <icons.right size={20} aria-hidden="true" />
      </button>
    </div>
  );
  return { list, onScroll: measure, reset, arrows };
}
