"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";
import { choiceRows, partOf, withPart } from "@/lib/variantChoices";
import { useProductChoice } from "./ProductChoice";

const FEW = 12;
/** With more colours than this the buttons are dots, all of them in view; the chosen name stands above. */
const NAMED_COLOURS = 6;
const choiceClass =
  "flex min-h-[3.375rem] items-center rounded-button border-2 border-border bg-field text-[0.9375rem] font-semibold leading-tight hover:border-input aria-pressed:border-primary aria-pressed:bg-selected";

function Dot({ hex, soldOut, large = false }: { hex: string | null; soldOut: boolean; large?: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={cn("relative grid shrink-0 place-items-center rounded-full shadow-[inset_0_0_0_1px_rgba(150,175,205,.8)]", large ? "size-8" : "size-[1.625rem]")}
      // Without a colour value, such as "Transparent": a chequered circle.
      style={{ background: hex ?? "repeating-conic-gradient(#d3dfe8 0 25%, #ffffff 0 50%) 0 0 / 12px 12px" }}
    >
      {soldOut && <span className="absolute h-0.5 w-9 -rotate-45 bg-foreground shadow-[0_0_0_1px_var(--bg-field)]" />}
    </span>
  );
}

/** One button for every colour. Without colours: a row per part of the titles, or one of whole titles. */
export function VariantPicker() {
  const { card, preview, variants, selected, select, name } = useProductChoice();
  const [all, setAll] = useState(false);
  if (!selected) return null;
  const isColour = card.hasColours && new Set(variants.map((variant) => variant.colour)).size === variants.length;
  if (!isColour && variants.length < 2) return null;

  const rows = card.hasColours ? null : choiceRows(variants);
  if (rows) {
    return (
      <div className="grid min-w-0 gap-5">
        {rows.map(({ label, values }, column) => (
          <div key={label} role="group" aria-label={label} className="min-w-0">
            <p className="mb-2.5 text-[0.9375rem] text-muted-foreground">
              {label}: <strong className="font-semibold text-foreground">{partOf(selected, column)}</strong>
            </p>
            <div className="flex flex-wrap gap-2.5">
              {values.map((value) => {
                const target = withPart(variants, selected, column, value);
                if (!target) return null;
                const soldOut = target.stock_status !== "in_stock";
                return (
                  <button
                    key={value} type="button" aria-pressed={value === partOf(selected, column)}
                    aria-label={soldOut ? `${value}, out of stock` : value} onClick={() => select(target.id)}
                    className={cn(choiceClass, "px-3.5 py-2 text-left")}
                  >
                    <span className="min-w-0 max-w-full [overflow-wrap:anywhere]">
                      {value}{" "}
                      {soldOut && <span className="block text-[0.8125rem] font-normal text-muted-foreground">Out of stock</span>}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (isColour && variants.length > NAMED_COLOURS) {
    return (
      <div role="group" aria-label="Colour" className="min-w-0">
        <p className="mb-1.5 text-[0.9375rem] text-muted-foreground">
          Colour: <strong className="font-semibold text-foreground">{name}</strong>
        </p>
        <div className={cn("grid grid-cols-6", !preview && "sm:grid-cols-10")}>
          {variants.map((variant) => {
            const look = card.variants.find((item) => item.id === variant.id);
            const text = look?.name ?? variant.title;
            const soldOut = variant.stock_status !== "in_stock";
            const label = soldOut ? `${text}, out of stock` : text;
            return (
              <button
                key={variant.id} type="button" aria-pressed={variant.id === selected.id} aria-label={label} title={label}
                onClick={() => select(variant.id)} className="group grid h-12 place-items-center rounded-md focus-visible:outline-offset-[-2px]"
              >
                <span className="rounded-full p-[3px] ring-primary group-hover:ring-2 group-aria-pressed:ring-[3px]">
                  <Dot hex={look?.hex ?? null} soldOut={soldOut} large />
                </span>
              </button>
            );
          })}
        </div>
        <p className="mt-1.5 text-sm text-muted-foreground">
          {variants.length} colours.{variants.some((variant) => variant.stock_status !== "in_stock") && " A line through a colour means it is out of stock."}
        </p>
      </div>
    );
  }

  let shown = all || variants.length <= FEW + 1 ? variants : variants.slice(0, FEW);
  if (!shown.includes(selected)) shown = [...shown.slice(0, -1), selected];
  // "Transparent" needs more room than a quarter of a phone, or than the narrowest wide button.
  const isLong = card.variants.some((item) => /\S{10}/.test(item.name));
  // "Forest Green" fits on two lines under its dot on a phone, but not beside it in the narrowest wide button.
  const needsWide = isLong || card.variants.some((item) => item.name.length >= 12);
  const label = isColour ? "Colour" : "Option";
  return (
    <div role="group" aria-label={label} className="min-w-0">
      <p className="mb-2.5 text-[0.9375rem] text-muted-foreground">
        {label}: <strong className="font-semibold text-foreground">{isColour ? name : selected.title}</strong>
      </p>
      <div className={isColour ? cn("grid gap-2.5", isLong ? "grid-cols-3" : "grid-cols-4", needsWide
        ? "wide:grid-cols-[repeat(auto-fill,minmax(8.75rem,1fr))]"
        : "wide:grid-cols-[repeat(auto-fill,minmax(7.8rem,1fr))]") : "flex flex-wrap gap-2.5"}>
        {shown.map((variant) => {
          const look = card.variants.find((item) => item.id === variant.id);
          const text = isColour && look ? look.name : variant.title;
          const soldOut = variant.stock_status !== "in_stock";
          return (
            <button
              key={variant.id} type="button" aria-pressed={variant.id === selected.id}
              aria-label={soldOut ? `${text}, out of stock` : text} onClick={() => select(variant.id)}
              className={cn(choiceClass, isColour
                ? "min-w-0 flex-col justify-center gap-1.5 px-0.5 py-2 text-center wide:flex-row wide:gap-2"
                : "gap-2.5 px-3.5 py-2 text-left")}
            >
              {(isColour || look?.hex) && <Dot hex={look?.hex ?? null} soldOut={soldOut} />}
              <span className="min-w-0 max-w-full [overflow-wrap:anywhere]">
                {text}{" "}
                {soldOut && <span className="block text-[0.8125rem] font-normal text-muted-foreground">Out of stock</span>}
              </span>
            </button>
          );
        })}
      </div>
      {shown.length < variants.length && (
        <button type="button" onClick={() => setAll(true)} className="mt-1 min-h-11 text-[0.9375rem] font-semibold text-primary hover:underline">
          Show all {variants.length} {isColour ? "colours" : "options"}
        </button>
      )}
    </div>
  );
}
