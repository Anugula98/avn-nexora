"use client";

import { useState } from "react";
import type { PrintSetting } from "@/lib/productDetails";

/** Nozzle, bed, speed and fan with their place on the scale, and a button that copies them. */
export function PrintSettings({ name, settings }: { name: string; settings: PrintSetting[] }) {
  const [message, setMessage] = useState("");

  async function copy() {
    const text = [name, ...settings.map((item) => `${item.name}: ${item.value}${item.note && ` (${item.note})`}`)].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setMessage("Copied");
    } catch {
      setMessage("Could not copy the settings.");
    }
    setTimeout(() => setMessage(""), 4000);
  }

  return (
    <section aria-label="Print settings">
      <dl className="flex flex-wrap gap-px bg-border">
        {settings.map((item) => (
          <div key={item.code} className="min-w-0 flex-[1_0_calc(50%-1px)] bg-surface px-4 py-5 wide:basis-[calc(25%-1px)] wide:px-7 wide:py-6">
            <dt className="text-[0.9375rem] text-muted-foreground">{item.name}</dt>
            <dd>
              <span className="block font-display text-xl font-semibold leading-[1.3] tracking-[-0.02em] wide:text-[1.75rem]">{item.value}</span>
              {item.bar && (
                <span aria-hidden="true" className="block">
                  <span className="relative mb-1.5 mt-3 block h-2.5 overflow-hidden rounded-full bg-[var(--track)]">
                    <span className="absolute inset-y-0 rounded-full bg-range" style={{ left: `${item.bar.start}%`, width: `${item.bar.length}%` }} />
                  </span>
                  <span className="flex justify-between text-[0.8125rem] text-muted-foreground"><span>{item.bar.from}</span><span>{item.bar.to}</span></span>
                </span>
              )}
              {item.note && <span className="mt-1.5 block text-sm text-muted-foreground">{item.note[0].toUpperCase() + item.note.slice(1)}</span>}
            </dd>
          </div>
        ))}
      </dl>
      <button type="button" onClick={() => void copy()} className="min-h-12 w-full border-t border-border px-4 font-semibold text-primary hover:bg-muted focus-visible:outline-offset-[-3px]">
        {message === "Copied" ? "Copied" : "Copy settings"}
      </button>
      <p role="status" className={message === "Copied" ? "sr-only" : "px-4 pb-3 text-center text-sm text-warning empty:hidden"}>{message}</p>
    </section>
  );
}
