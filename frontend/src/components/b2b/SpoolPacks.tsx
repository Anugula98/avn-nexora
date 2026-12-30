"use client";

import { useState } from "react";
import Link from "next/link";
import { SpoolPicture } from "@/components/catalog/SpoolPicture";
import { buttonVariants } from "@/components/ui/button";
import { formatPrice } from "@/lib/price";
import type { SpoolPrices } from "@/services/help";

const spools = (count: number) => `${count} ${count === 1 ? "spool" : "spools"}`;

/** What one spool costs alone and in each pack, at the prices of the shop today. */
export function SpoolPacks({ prices, onAsk }: { prices: SpoolPrices; onAsk: () => void }) {
  const { rows, label, spool_size: size } = prices;
  const most = rows[rows.length - 1];
  const [selected, setSelected] = useState((rows.filter((item) => item.in_stock !== false).pop() ?? most).spools); // 0: more than the biggest pack
  const row = rows.find((item) => item.spools === selected);
  const soldOut = row?.in_stock === false;
  const saving = Number(row?.saving_inr ?? 0);
  return (
    <section className="store-width pg-section pg-bulk" aria-labelledby="spool-packs">
      <div className="flex flex-col justify-center">
        <h2 id="spool-packs">More spools, less per spool</h2>
        <p className="mb-5 mt-3 text-muted-foreground">{size} spools of {label} at today’s full shop prices.</p>
        <div role="group" aria-label="Number of spools" className="grid gap-2.5">
          {rows.map((item) => (
            <button key={item.spools} type="button" className="pg-pack" aria-pressed={item.spools === selected} onClick={() => setSelected(item.spools)}>
              <span>{spools(item.spools)}</span>
              <span className="text-muted-foreground">{formatPrice(item.each_inr)} each</span>
              <strong>{formatPrice(item.price_inr)}</strong>
            </button>
          ))}
          <button type="button" className="pg-pack" aria-pressed={!row} onClick={() => setSelected(0)}>
            <span>More</span><span className="text-muted-foreground">Ask for a price</span><strong>Offer</strong>
          </button>
        </div>
      </div>
      <div className="pg-box flex flex-col overflow-hidden">
        <div className="pg-pile"><SpoolPicture colour="#1277e0" spools={row?.spools ?? 10} /></div>
        <div className="pg-pack-end">
          <p aria-live="polite">
            <strong className="block font-display text-2xl">{row ? `${spools(row.spools)} for ${formatPrice(row.price_inr)}` : `More than ${spools(most.spools)}`}</strong>
            <span className={saving > 0 ? "text-success" : "text-muted-foreground"}>
              {!row ? "Tell us how many spools you need"
                : saving > 0 ? `You save ${formatPrice(row.saving_inr)} on ${row.spools} single spools` : "Single spool price"}
            </span>
            {soldOut && <span className="block text-muted-foreground">Out of stock now. Ask us when it is back.</span>}
          </p>
          {row && !soldOut
            ? <Link href={`/products/${encodeURIComponent(row.slug)}`} className={buttonVariants({ size: "lg", variant: "cart" })}>{row.spools === 1 ? `View ${label}` : `View the ${row.spools} pack`}</Link>
            : <a href="#enterprise-enquiry" onClick={onAsk} className={buttonVariants({ size: "lg", variant: "cart" })}>Ask for an offer</a>}
        </div>
      </div>
    </section>
  );
}
