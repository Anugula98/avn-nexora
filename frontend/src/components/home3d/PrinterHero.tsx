"use client";

import { icons } from "@/components/ui/icons";
import Link from "next/link";
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { useTheme } from "@/components/layout/ThemeProvider";
import { canRun3D } from "@/lib/webgl";
import { whenIdle } from "@/lib/whenIdle";
import type { StorefrontColour, StorefrontLink } from "@/services/storefront";
import type { PrinterScene } from "@/three/printerScene";
import { Swatches } from "@/components/ui/swatches";

const standardColours: StorefrontColour[] = [
  { name: "Sky blue", hex: "#35b8d8" }, { name: "Orange", hex: "#f08a24" }, { name: "Red", hex: "#d3262f" },
  { name: "Mint", hex: "#8fdcb4" }, { name: "White", hex: "#f1f3f4" }, { name: "Grey", hex: "#555d64" },
];

interface PrinterHeroProps {
  title: string;
  text?: string;
  part?: string;
  colours?: StorefrontColour[];
  links: StorefrontLink[];
  /** The hero picture: shown until the 3D printer is ready, and for good where 3D does not run. */
  poster?: ReactNode;
}

export function PrinterHero({ title, text, part = "vase", colours, links, poster }: PrinterHeroProps) {
  const { theme } = useTheme();
  const palette = colours?.length ? colours : standardColours;
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef<PrinterScene | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "off">("loading");
  const [layer, setLayer] = useState({ now: 1, total: 110 });
  const [playing, setPlaying] = useState(true);
  const [picked, setPicked] = useState(0);
  const colour = palette[picked] ?? palette[0];
  const latest = useRef({ theme, hex: colour.hex });

  useEffect(() => {
    latest.current = { theme, hex: colour.hex };
    scene.current?.setTheme(theme);
    scene.current?.setColor(colour.hex);
  }, [theme, colour.hex]);

  useEffect(() => {
    let gone = false;
    const cancel = whenIdle(() => {
      if (!canRun3D()) {
        setState("off");
        return;
      }
      // three.js is downloaded here, after the text is on screen.
      Promise.all([import("@/three/printerScene"), import("@/three/fonts").then((fonts) => fonts.fontsReady)])
        .then(([{ createPrinterScene }]) => {
          if (gone || !canvas.current) return;
          scene.current = createPrinterScene(canvas.current, {
            part, theme: latest.current.theme, color: latest.current.hex,
            onLayer: (now, total) => setLayer({ now, total }),
          });
          setPlaying(true);
          setState("ready");
        })
        .catch((error) => {
          console.warn("3D view unavailable:", error);
          if (!gone) setState("off");
        });
    });
    return () => {
      gone = true;
      cancel();
      scene.current?.destroy();
      scene.current = null;
    };
  }, [part]);

  const ready = state === "ready";
  const progress = `${((layer.now - 1) / Math.max(1, layer.total - 1)) * 100}%`;
  return (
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
        <div className="h3d-panel">
          <button
            type="button" className="h3d-round" aria-label={playing ? "Pause printing" : "Resume printing"}
            onClick={() => { scene.current?.setPlaying(!playing); setPlaying(!playing); }}
          >
            {playing ? <icons.pause size={20} aria-hidden="true" /> : <icons.play size={20} aria-hidden="true" />}
          </button>
          <label className="h3d-layers">
            <span>Layer <b>{layer.now}</b> of {layer.total}</span>
            <input
              type="range" min={1} max={layer.total} value={layer.now}
              style={{ "--progress": progress } as CSSProperties}
              onChange={(event) => { setPlaying(false); scene.current?.setLayer(Number(event.target.value)); }}
            />
          </label>
          <Swatches
            label="Filament colour" selected={palette.indexOf(colour)} onSelect={(key) => setPicked(Number(key))}
            items={palette.map(({ name, hex }, index) => ({ key: index, name, hex }))}
          />
        </div>
      </div>
      <div className="h3d-media">
        {poster && <div className="h3d-poster" aria-hidden={ready || undefined}>{poster}</div>}
        <canvas
          ref={canvas}
          {...(ready ? { role: "img", "aria-label": "3D printer building a part. Drag to turn it." } : { "aria-hidden": true })}
        />
      </div>
    </section>
  );
}
