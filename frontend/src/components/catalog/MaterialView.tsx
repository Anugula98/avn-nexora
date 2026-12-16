"use client";

import type { ComponentProps } from "react";
import { Turntable } from "@/components/three/Turntable";
import { icons } from "@/components/ui/icons";
import { NEUTRAL_COLOUR, type CardProduct, type CardVariant } from "./mapProduct";

/** Flat spool in the selected colour, for devices without 3D and while the 3D view loads. */
function FlatSpool({ colour }: { colour: string }) {
  return (
    <svg className="w-3/5" viewBox="0 0 100 100" aria-hidden="true">
      <circle cx="50" cy="50" r="48" fill="var(--graphite)" />
      <circle cx="50" cy="50" r="33" fill="none" stroke={colour} strokeWidth="20" />
      <circle cx="50" cy="50" r="18" fill="var(--on-graphite)" />
      <circle cx="50" cy="50" r="9" fill="var(--graphite)" />
    </svg>
  );
}

/** A spool or resin bottle in the selected colour. Render it only when `card.model` is set. */
export function MaterialView({ card, variant, ...view }: {
  card: CardProduct;
  variant?: CardVariant;
} & Pick<ComponentProps<typeof Turntable>, "drag" | "viewRef" | "zoom">) {
  const spool = card.model === "spool";
  const colour = variant?.hex ?? (spool ? NEUTRAL_COLOUR : undefined);
  return (
    <Turntable
      model={card.model ?? undefined} plain={!card.ownBrand}
      options={{ finish: card.finish, label: card.label }} colour={colour}
      angle={spool ? -0.62 : 0} elevation={0.12} zoom={1.12}
      label={`3D illustration of ${card.title}${variant && card.hasColours ? ` in ${variant.name}` : ""}`}
      fallback={spool ? <FlatSpool colour={colour!} /> : <icons.noImage size={24} aria-hidden="true" />}
      {...view}
    />
  );
}
