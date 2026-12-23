"use client";

import { specTables } from "@/lib/productDetails";
import { cn } from "@/lib/utils";
import { useProductChoice } from "./ProductChoice";
import { panelClass } from "./ProductSections";

/** Every specification of the chosen variant. */
export function SpecTables() {
  const { product, selected } = useProductChoice();
  const tables = specTables(product, selected);
  if (!tables.length) return null;
  return (
    <section id="specifications" aria-label="Specifications" className={cn("mt-5 grid scroll-mt-6 gap-5", tables.length === 2 ? "wide:grid-cols-2" : tables.length > 2 && "wide:grid-cols-3")}>
      {tables.map((table) => (
        <div key={table.code} className={`${panelClass} min-w-0 px-6 pb-3.5 pt-6`}>
          <h2 id={`spec-${table.code}`} className="mb-2 text-xl font-bold tracking-[-0.01em]">{table.name}</h2>
          <table aria-labelledby={`spec-${table.code}`} className="w-full table-fixed text-left text-[0.9375rem]">
            <tbody>
              {table.rows.map((row) => (
                <tr key={row.code} className="border-b border-border align-top last:border-0">
                  <th scope="row" className="w-1/2 break-words py-[0.6875rem] pr-2 font-normal text-muted-foreground">{row.name}</th>
                  <td className="w-1/2 py-[0.6875rem] [overflow-wrap:anywhere]">{row.value}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </section>
  );
}
