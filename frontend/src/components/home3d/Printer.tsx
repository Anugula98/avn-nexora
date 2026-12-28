"use client";

import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { useTheme } from "@/components/layout/ThemeProvider";
import { icons } from "@/components/ui/icons";
import { Swatches } from "@/components/ui/swatches";
import { canRun3D } from "@/lib/webgl";
import { whenIdle } from "@/lib/whenIdle";
import type { StorefrontColour } from "@/services/storefront";
import type { PrinterScene } from "@/three/printerScene";

export const standardColours: StorefrontColour[] = [
  { name: "Sky blue", hex: "#35b8d8" }, { name: "Orange", hex: "#f08a24" }, { name: "Red", hex: "#d3262f" },
  { name: "Mint", hex: "#8fdcb4" }, { name: "White", hex: "#f1f3f4" }, { name: "Grey", hex: "#555d64" },
];

/**
 * The live 3D printer with its pause button, layer slider and colours. The hero and the "Live 3D
 * printer" banner each decide where the picture and the controls go.
 */
export function Printer({ part = "vase", colours, active = true, theme: fixedTheme, children }: {
  part?: string;
  colours?: StorefrontColour[];
  /** While false nothing is drawn, and three.js is not downloaded before it was true once. */
  active?: boolean;
  /** For a place that looks the same in both themes. */
  theme?: "light" | "dark";
  children: (parts: { state: "loading" | "ready" | "off"; canvas: ReactNode; panel: ReactNode }) => ReactNode;
}) {
  const site = useTheme().theme;
  const theme = fixedTheme ?? site;
  const palette = colours?.length ? colours : standardColours;
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef<PrinterScene | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "off">("loading");
  const [layer, setLayer] = useState({ now: 1, total: 110 });
  const [playing, setPlaying] = useState(true);
  const [picked, setPicked] = useState(0);
  const [wanted, setWanted] = useState(active);
  if (active && !wanted) setWanted(true); // Once downloaded, it stays for the next time round.
  const colour = palette[picked] ?? palette[0];
  const latest = useRef({ theme, hex: colour.hex });
  const shown = useRef(active);
  const latestPlaying = useRef(playing);
  useEffect(() => { latestPlaying.current = playing; }, [playing]);

  useEffect(() => {
    latest.current = { theme, hex: colour.hex };
    scene.current?.setTheme(theme);
    scene.current?.setColor(colour.hex);
  }, [theme, colour.hex]);

  useEffect(() => {
    if (!wanted) return;
    // Checked at once, so that the picture comes early where the printer does not.
    if (!canRun3D()) {
      const timer = window.setTimeout(() => setState("off"));
      return () => window.clearTimeout(timer);
    }
    let gone = false;
    const cancel = whenIdle(() => {
      // three.js is downloaded here, after the text is on screen.
      Promise.all([import("@/three/printerScene"), import("@/three/fonts").then((fonts) => fonts.fontsReady)])
        .then(([{ createPrinterScene }]) => {
          if (gone || !canvas.current) return;
          scene.current = createPrinterScene(canvas.current, {
            part, theme: latest.current.theme, color: latest.current.hex,
            onLayer: (now, total) => setLayer({ now, total }),
          });
          setPlaying(true);
          if (!shown.current) scene.current.setPlaying(false);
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
  }, [part, wanted]);

  // Out of view it stands still, and goes on where it was unless the visitor had paused it.
  useEffect(() => {
    shown.current = active;
    if (!active) scene.current?.setPlaying(false);
    else if (latestPlaying.current) scene.current?.setPlaying(true);
  }, [active]);

  const ready = state === "ready";
  const progress = `${((layer.now - 1) / Math.max(1, layer.total - 1)) * 100}%`;
  return children({
    state,
    canvas: (
      <canvas
        ref={canvas} data-ready={ready}
        {...(ready ? { role: "img", "aria-label": "3D printer building a part. Drag to turn it." } : { "aria-hidden": true })}
      />
    ),
    panel: (
      <div className="h3d-panel" data-ready={ready}>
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
    ),
  });
}
