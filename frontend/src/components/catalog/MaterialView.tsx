"use client";

import type { ComponentProps } from "react";
import { Turntable } from "@/components/three/Turntable";
import { icons } from "@/components/ui/icons";
import { NEUTRAL_COLOUR, type CardProduct, type CardVariant } from "./mapProduct";
import { packSize, SpoolPicture } from "./SpoolPicture";

/** Flat spool without a label, for other brands: our pictures say AVN Nexora. */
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
  const pack = spool ? packSize(card.spools) : 1;
  const colour = variant?.hex ?? (spool ? NEUTRAL_COLOUR : undefined);
  return (
    <Turntable
      model={pack > 1 ? "pack" : card.model ?? undefined} plain={!card.ownBrand}
      options={{ finish: card.finish, label: card.label, spools: pack }} colour={colour}
      angle={spool && pack === 1 ? -0.62 : 0} elevation={pack > 1 ? 0.32 : 0.12} zoom={1.12}
      label={`3D illustration of ${card.title}${variant && card.hasColours ? ` in ${variant.name}` : ""}`}
      fallback={spool ? card.ownBrand ? <SpoolPicture colour={colour!} spools={card.spools} /> : <FlatSpool colour={colour!} /> : <icons.noImage size={24} aria-hidden="true" />}
      {...view}
    />
  );
}
