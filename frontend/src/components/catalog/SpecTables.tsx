"use client";

import { useState } from "react";
import { specTables } from "@/lib/productDetails";
import { cn } from "@/lib/utils";
import { useProductChoice } from "./ProductChoice";

/** Every specification of the chosen variant, all together or one group at a time. */
export function SpecTables() {
  const { product, selected } = useProductChoice();
  const [picked, setPicked] = useState("");
  const tables = specTables(product, selected);
  if (!tables.length) return null;
  const only = tables.find((table) => table.code === picked);
  const rows = (only ? [only] : tables).flatMap((table) => table.rows.map((row) => ({ ...row, key: `${table.code}-${row.code}` })));
  return (
    <section aria-label="Specifications">
      {tables.length > 1 && (
        <div role="group" aria-label="Show specifications" className="grid grid-cols-2 gap-px border-b border-border bg-border wide:flex">
          {[{ code: "", name: "All" }, ...tables].map(({ code, name }) => (
            <button
              key={code} type="button" aria-pressed={(only?.code ?? "") === code} onClick={() => setPicked(code)}
              className="min-h-12 flex-1 bg-surface px-3 text-[0.9375rem] font-semibold last:odd:col-span-2 hover:bg-muted focus-visible:outline-offset-[-3px] aria-pressed:bg-selected aria-pressed:text-primary"
            >
              {name}
            </button>
          ))}
        </div>
      )}
      {/* The cells of the last line grow, so no line has an empty end. */}
      <dl className="flex flex-wrap gap-px bg-border">
        {rows.map((row) => (
          <div key={row.key} className={cn(
            "min-w-0 flex-[1_0_calc(50%-1px)] bg-surface px-4 py-3 wide:px-6",
            row.value.length > 60 ? "wide:basis-[calc(50%-1px)]" : "wide:basis-[calc(25%-1px)]",
          )}>
            <dt className="text-sm text-muted-foreground">{row.name}</dt>
            <dd className="mt-0.5 font-semibold [overflow-wrap:anywhere]">{row.value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
