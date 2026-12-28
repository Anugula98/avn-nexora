"use client";

import type { ReactNode } from "react";
import { BannerCarousel } from "@/components/banners/BannerCarousel";
import { FallbackImage } from "@/components/media/FallbackImage";
import { staysDark, type Banner } from "@/services/banners";
import type { StorefrontColour } from "@/services/storefront";
import { Printer, standardColours } from "./Printer";

const NOTHING = "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==";

/**
 * The first frame of the live printer, there at once while the printer itself loads. It lies exactly
 * where the printer will stand, for the wide layout only (`wide` in three/printerScene.js); phones and
 * devices with reduced motion do not download it. After a change to the printer, make the file again.
 */
function PrinterStill({ first, dark }: { first: boolean; dark: boolean }) {
  // Each theme has its own light. Dark is the standard theme, so its picture loads at once; "lazy"
  // keeps the browser from downloading the light one in dark mode.
  return [["bn-on-dark", "printer"], ["bn-on-light", "printer-light"]].slice(0, dark ? 1 : 2).map(([on, file]) => (
    <picture key={file} className={dark ? "bn-still" : `bn-still ${on}`}>
      <source media="(min-width: 901px) and (pointer: fine) and (prefers-reduced-motion: no-preference)" srcSet={`/storefront/${file}.webp`} />
      <img src={NOTHING} alt="" loading={on === "bn-on-light" ? "lazy" : undefined} fetchPriority={first ? "high" : "low"} />
    </picture>
  ));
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
        <Printer part={part} colours={colours} active={active} theme={staysDark(banner) ? "dark" : undefined}>
          {({ state, canvas, panel }) => layout(
            <div className="bn-media bn-printer" data-hero3d={state}>
              {/* Not while the printer loads: a different picture would flash on every visit. */}
              {state === "off" && (
                <div className="bn-poster">
                  {banner.image ? (
                    <>
                      <span className={banner.image.light ? "bn-on-dark" : undefined}>
                        <FallbackImage src={banner.image.src} srcSet={banner.image.srcset} sizes="100vw" alt={banner.image.alt} loading="lazy" fallback={poster} />
                      </span>
                      {banner.image.light && (
                        <span className="bn-on-light">
                          <FallbackImage src={banner.image.light.src} srcSet={banner.image.light.srcset} sizes="100vw" alt={banner.image.alt} loading="lazy" />
                        </span>
                      )}
                    </>
                  ) : (
                    <>
                      <span className="bn-on-dark">{poster}</span>
                      {/* The hero picture is dark, so light mode has a still of the printer instead. */}
                      <FallbackImage className="bn-on-light bn-poster-printer" src="/storefront/printer-light-poster.webp" alt="3D printer with a printed vase" loading="lazy" />
                    </>
                  )}
                </div>
              )}
              {hasStill && state !== "off" && <PrinterStill first={banner === banners[0]} dark={staysDark(banner)} />}
              {canvas}
            </div>,
            panel,
          )}
        </Printer>
      )}
    />
  );
}
