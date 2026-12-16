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
  /** Turns all the way round by dragging, instead of following the pointer a little. */
  drag?: boolean;
  /** Shown until the 3D view is ready, and for good where 3D does not run. */
  fallback?: ReactNode;
}

/** A 3D object that follows the pointer. All of them share one WebGL renderer (three/turntable.js). */
export function Turntable({
  model, options, colour, glb, create, angle, elevation, zoom, plain = false, label, viewRef, drag = false, fallback,
}: TurntableProps) {
  const frame = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const view = useRef<View | null>(null);
  const latest = useRef({ options, colour, create });
  const near = useInView(frame, "200px");
  const [wanted, setWanted] = useState(false);
  const [three, setThree] = useState<Engine | null>(null);
  const [ready, setReady] = useState(false);
  if (near && !wanted) setWanted(true);

  useEffect(() => { latest.current = { options, colour, create }; });
  useEffect(() => { if (colour) view.current?.setColor(colour); }, [colour]);

  useEffect(() => {
    if (!wanted) return;
    let gone = false;
    loadEngine().then((engine) => { if (!gone) setThree(() => engine); })
      .catch((error) => console.warn("3D view unavailable:", error));
    return () => { gone = true; };
  }, [wanted]);

  useEffect(() => {
    if (!three) return;
    let gone = false;
    const start = async () => {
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
    };
    start().catch((error) => console.warn("3D view unavailable:", error));
    return () => {
      gone = true;
      view.current?.destroy();
      view.current = null;
      if (viewRef) viewRef.current = null;
    };
  }, [three, model, glb, plain, angle, elevation, zoom, viewRef]);

  useEffect(() => {
    const box = frame.current;
    if (!drag || !box) return;
    let from: { x: number; y: number } | null = null;
    let pitch = 0;
    const down = (event: PointerEvent) => {
      if (event.button) return;
      from = { x: event.clientX, y: event.clientY };
      box.setPointerCapture(event.pointerId);
    };
    const move = (event: PointerEvent) => {
      if (!from || !view.current) return;
      pitch = Math.min(0.9, Math.max(-0.15, pitch + (event.clientY - from.y) * 0.006));
      view.current.turn(view.current.yaw + (event.clientX - from.x) * 0.012, pitch);
      from = { x: event.clientX, y: event.clientY };
    };
    const up = () => { from = null; };
    box.addEventListener("pointerdown", down);
    box.addEventListener("pointermove", move);
    box.addEventListener("pointerup", up);
    box.addEventListener("pointercancel", up);
    return () => {
      box.removeEventListener("pointerdown", down);
      box.removeEventListener("pointermove", move);
      box.removeEventListener("pointerup", up);
      box.removeEventListener("pointercancel", up);
    };
  }, [drag]);

  // Listen on the whole card, so the object also turns while the pointer is over its text.
  useEffect(() => {
    if (drag) return;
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
  }, [drag]);

  return (
    <div ref={frame} className="turntable" data-ready={ready} data-drag={drag || undefined}>
      <div className="turntable-fallback">{fallback}</div>
      {three && <canvas ref={canvas} {...(label && ready ? { role: "img", "aria-label": label } : { "aria-hidden": true })} />}
    </div>
  );
}
