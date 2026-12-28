"use client";

import type { ReactNode } from "react";
import { BannerCarousel } from "@/components/banners/BannerCarousel";
import { FallbackImage } from "@/components/media/FallbackImage";
import type { Banner } from "@/services/banners";
import type { StorefrontColour } from "@/services/storefront";
import { Printer, standardColours } from "./Printer";

const NOTHING = "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==";

/**
 * The first frame of the live printer, there at once while the printer itself loads. It lies exactly
 * where the printer will stand, for the wide layout only (`wide` in three/printerScene.js); phones and
 * devices with reduced motion do not download it. After a change to the printer, make the file again.
 */
function PrinterStill({ first }: { first: boolean }) {
  return (
    <picture className="bn-still">
      <source media="(min-width: 901px) and (pointer: fine) and (prefers-reduced-motion: no-preference)" srcSet="/storefront/printer.webp" />
      <img src={NOTHING} alt="" fetchPriority={first ? "high" : "low"} />
    </picture>
  );
}

/** The large banners of the home page. A "Live 3D printer" banner shows the printer of the hero. */
export function HomeBanners({ banners, part, colours, poster }: {
  banners: Banner[];
  part?: string;
  colours?: StorefrontColour[];
  /** The hero picture: shown where 3D does not run, if the banner has no picture of its own. */
  poster?: ReactNode;
}) {
  // The picture has the standard filament colour. With another one it would change before your eyes.
  const hasStill = !colours?.length || colours[0].hex.toLowerCase() === standardColours[0].hex;
  return (
    <BannerCarousel
      banners={banners}
      renderPrinter={({ banner, active, layout }) => (
        <Printer part={part} colours={colours} active={active} theme="dark">
          {({ state, canvas, panel }) => layout(
            <div className="bn-media bn-printer" data-hero3d={state}>
              {/* Not while the printer loads: a different picture would flash on every visit. */}
              {state === "off" && (
                <div className="bn-poster">
                  {banner.image
                    ? <FallbackImage src={banner.image.src} srcSet={banner.image.srcset} sizes="100vw" alt={banner.image.alt} fallback={poster} />
                    : poster}
                </div>
              )}
              {hasStill && state !== "off" && <PrinterStill first={banner === banners[0]} />}
              {canvas}
            </div>,
            panel,
          )}
        </Printer>
      )}
    />
  );
}
