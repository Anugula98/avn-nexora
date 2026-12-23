"use client";

import { useState } from "react";
import type { PrintSetting } from "@/lib/productDetails";
import { panelClass, panelTitle } from "./ProductSections";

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
    <section id="print-settings" aria-labelledby="print-settings-title" className={`${panelClass} mt-5 scroll-mt-6 px-7 pb-7 pt-[1.625rem]`}>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <h2 id="print-settings-title" className={panelTitle}>Print settings</h2>
        <button type="button" onClick={() => void copy()} className="min-h-11 rounded-md border border-primary px-[1.125rem] text-[0.9375rem] font-semibold text-primary hover:bg-muted">
          {message === "Copied" ? "Copied" : "Copy settings"}
        </button>
        <p role="status" className={message === "Copied" ? "sr-only" : "basis-full text-sm text-warning empty:hidden"}>{message}</p>
      </div>
      <dl className="grid grid-cols-2 gap-x-3.5 gap-y-5 wide:grid-cols-4 wide:gap-x-8">
        {settings.map((item) => (
          <div key={item.code} className="min-w-0">
            <dt className="text-[0.9375rem] text-muted-foreground">{item.name}</dt>
            <dd>
              <span className="block font-display text-xl font-semibold leading-[1.3] tracking-[-0.02em] wide:text-[1.75rem]">{item.value}</span>
              {item.bar && (
                <span aria-hidden="true" className="block">
                  <span className="relative mb-1.5 mt-3 block h-2 overflow-hidden rounded-full bg-[var(--track)]">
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
    </section>
  );
}
