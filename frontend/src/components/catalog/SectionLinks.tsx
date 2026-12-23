"use client";

import { useEffect, useState } from "react";

/** Links to the sections below, which all stay visible. The one in view is marked. */
export function SectionLinks({ items }: { items: { id: string; label: string }[] }) {
  const [current, setCurrent] = useState(items[0]?.id);

  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return;
    const inView = new Set<string>();
    const observer = new IntersectionObserver((entries) => {
      for (const { target, isIntersecting } of entries) {
        if (isIntersecting) inView.add(target.id);
        else inView.delete(target.id);
      }
      const first = items.find((item) => inView.has(item.id));
      const top = document.getElementById(items[0].id)?.getBoundingClientRect().top ?? 0;
      if (first) setCurrent(first.id);
      else if (top > 0) setCurrent(items[0].id); // back above the sections
    }, { rootMargin: "-15% 0px -70% 0px" });
    for (const { id } of items) {
      const section = document.getElementById(id);
      if (section) observer.observe(section);
    }
    return () => observer.disconnect();
  }, [items]);

  if (items.length < 2) return null;
  return (
    <nav aria-label="On this page" className="mt-11 overflow-x-auto border-b border-border [scrollbar-width:none]">
      <ul className="flex gap-1.5 pt-1">
        {items.map((item) => (
          <li key={item.id} className="flex-none">
            <a
              href={`#${item.id}`} aria-current={item.id === current ? "location" : undefined} onClick={() => setCurrent(item.id)}
              className="block rounded-t-button bg-surface px-[1.375rem] py-[0.8125rem] font-semibold hover:text-primary focus-visible:outline-offset-[-3px] aria-[current]:bg-cart aria-[current]:font-bold aria-[current]:text-[color:var(--cart-text)]"
            >
              {item.label}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
