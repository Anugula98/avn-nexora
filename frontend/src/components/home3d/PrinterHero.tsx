"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import type { StorefrontColour, StorefrontLink } from "@/services/storefront";
import { Printer } from "./Printer";

interface PrinterHeroProps {
  title: string;
  text?: string;
  part?: string;
  colours?: StorefrontColour[];
  links: StorefrontLink[];
  /** The hero picture: shown until the 3D printer is ready, and for good where 3D does not run. */
  poster?: ReactNode;
}

/** The top of the home page while no large banner is live. */
export function PrinterHero({ title, text, part, colours, links, poster }: PrinterHeroProps) {
  return (
    <Printer part={part} colours={colours}>
      {({ state, canvas, panel }) => (
        <section className="h3d-hero" data-hero3d={state} aria-labelledby="home-title">
          <div className="store-width h3d-hero-body">
            <div className="h3d-hero-copy">
              <h1 id="home-title">{title}</h1>
              {text && <p>{text}</p>}
              {links.length > 0 && (
                <div className="h3d-actions">
                  {links.map((link, index) => (
                    <Link key={link.href} href={link.href} className={`h3d-button ${index === 0 ? "h3d-primary" : ""}`}>
                      {link.label}
                    </Link>
                  ))}
                </div>
              )}
            </div>
            {/* Keeps its place while hidden, so nothing moves when the printer appears. */}
            {panel}
          </div>
          <div className="h3d-media">
            {poster && <div className="h3d-poster" aria-hidden={state === "ready" || undefined}>{poster}</div>}
            {canvas}
          </div>
        </section>
      )}
    </Printer>
  );
}
