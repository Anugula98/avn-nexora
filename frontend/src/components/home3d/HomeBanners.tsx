"use client";

import type { ReactNode } from "react";
import { BannerCarousel } from "@/components/banners/BannerCarousel";
import { FallbackImage } from "@/components/media/FallbackImage";
import type { Banner } from "@/services/banners";
import type { StorefrontColour } from "@/services/storefront";
import { Printer } from "./Printer";

/** The large banners of the home page. A "Live 3D printer" banner shows the printer of the hero. */
export function HomeBanners({ banners, part, colours, poster }: {
  banners: Banner[];
  part?: string;
  colours?: StorefrontColour[];
  /** The hero picture: shown where 3D does not run, if the banner has no picture of its own. */
  poster?: ReactNode;
}) {
  return (
    <BannerCarousel
      banners={banners}
      renderPrinter={({ banner, active, layout }) => (
        <Printer part={part} colours={colours} active={active} theme="dark">
          {({ state, canvas, panel }) => layout(
            <div className="bn-media bn-printer" data-hero3d={state}>
              {/* Not while the printer loads: another picture would flash on every visit. */}
              {state === "off" && (
                <div className="bn-poster">
                  {banner.image
                    ? <FallbackImage src={banner.image.src} srcSet={banner.image.srcset} sizes="100vw" alt={banner.image.alt} fallback={poster} />
                    : poster}
                </div>
              )}
              {canvas}
            </div>,
            panel,
          )}
        </Printer>
      )}
    />
  );
}
