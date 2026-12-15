"use client";

import { useEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { useInView } from "@/hooks/useInView";
import { canRun3D } from "@/lib/webgl";
import { whenIdle } from "@/lib/whenIdle";
import type { Turntable as View, TurntableModel } from "@/three/turntable";

type Engine = typeof import("@/three/turntable");

let engine: Promise<Engine | null> | undefined;

/** One check and one download for every card: null where this device does not get 3D. */
function loadEngine(): Promise<Engine | null> {
  engine ??= new Promise<void>((resolve) => { whenIdle(resolve); }).then(async () => {
    if (!canRun3D()) return null;
    const [turntable, fonts] = await Promise.all([import("@/three/turntable"), import("@/three/fonts")]);
    await fonts.fontsReady; // Labels are drawn with the page fonts.
    return turntable;
  });
  return engine;
}

/** A built-in model without its AVN Nexora label, for products of other brands. */
async function plainModel(model: string, options: Record<string, unknown>) {
  const { MODELS } = await import("@/three/models");
  return () => {
    const made = MODELS[model](options);
    made.group.traverse((item) => {
      const { material } = item as { material?: { map?: unknown } };
      if (material?.map) item.visible = false;
    });
    return made;
  };
}

interface TurntableProps {
  model?: string;
  options?: Record<string, unknown>;
  colour?: string;
  /** Address of a .glb file, used instead of the built-in model. */
  glb?: string | null;
  create?: () => TurntableModel;
  angle?: number;
  elevation?: number;
  zoom?: number;
  plain?: boolean;
  /** Names the 3D picture for screen readers. Without it the picture is decorative. */
  label?: string;
  viewRef?: RefObject<View | null>;
  /** Shown until the 3D view is ready, and for good where 3D does not run. */
  fallback?: ReactNode;
}

/** A 3D object that follows the pointer. All of them share one WebGL renderer (three/turntable.js). */
export function Turntable({
  model, options, colour, glb, create, angle, elevation, zoom, plain = false, label, viewRef, fallback,
}: TurntableProps) {
  const frame = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const view = useRef<View | null>(null);
  const latest = useRef({ options, colour, create });
  const near = useInView(frame, "200px");
  const [wanted, setWanted] = useState(false);
  const [ready, setReady] = useState(false);
  if (near && !wanted) setWanted(true);

  useEffect(() => { latest.current = { options, colour, create }; });
  useEffect(() => { if (colour) view.current?.setColor(colour); }, [colour]);

  useEffect(() => {
    if (!wanted) return;
    let gone = false;
    loadEngine().then(async (three) => {
      if (!three || gone) return;
      const current = () => ({
        ...latest.current.options,
        ...(latest.current.colour && { color: latest.current.colour }),
      });
      let make = latest.current.create;
      if (glb) {
        const loaded = await three.loadGlb(glb).catch(() => null);
        if (loaded) make = () => loaded;
        else if (!model) return; // Nothing else to draw: the fallback stays.
      } else if (plain && model) {
        make = await plainModel(model, current());
      }
      if (gone || !canvas.current) return;
      view.current = three.addTurntable(canvas.current, {
        model, options: current(), create: make, angle, elevation, zoom,
        onReady: () => {
          if (gone) return;
          // A colour picked while the model was being built.
          if (latest.current.colour) view.current?.setColor(latest.current.colour);
          setReady(true);
        },
      });
      if (viewRef) viewRef.current = view.current;
    }).catch((error) => console.warn("3D view unavailable:", error));
    return () => {
      gone = true;
      view.current?.destroy();
      view.current = null;
      if (viewRef) viewRef.current = null;
    };
  }, [wanted, model, glb, plain, angle, elevation, zoom, viewRef]);

  // Listen on the whole card, so the object also turns while the pointer is over its text.
  useEffect(() => {
    const card = frame.current?.closest<HTMLElement>("[data-turn]") ?? frame.current;
    if (!card) return;
    const move = (event: PointerEvent) => {
      const box = card.getBoundingClientRect();
      view.current?.turn(
        ((event.clientX - box.left) / box.width - 0.5) * 1.7,
        ((event.clientY - box.top) / box.height - 0.5) * 0.3,
      );
    };
    const leave = () => view.current?.turn(0, 0);
    card.addEventListener("pointermove", move);
    card.addEventListener("pointerleave", leave);
    return () => {
      card.removeEventListener("pointermove", move);
      card.removeEventListener("pointerleave", leave);
    };
  }, []);

  return (
    <div ref={frame} className="h3d-turntable" data-ready={ready}>
      <div className="h3d-turntable-fallback">{fallback}</div>
      <canvas ref={canvas} {...(label && ready ? { role: "img", "aria-label": label } : { "aria-hidden": true })} />
    </div>
  );
}
