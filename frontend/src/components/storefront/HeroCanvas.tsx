"use client";

import { useEffect, useRef } from "react";
import { createHeroScene, type HeroSceneHandle } from "@/lib/three/heroScene";
import { maxPixelRatio } from "@/lib/webgl";

interface HeroCanvasProps {
  active: boolean;
  onReady: () => void;
  onFail: () => void;
}

/** Loaded on demand by Hero3D; this module is what pulls in three.js. */
export default function HeroCanvas({ active, onReady, onFail }: HeroCanvasProps) {
  const host = useRef<HTMLDivElement>(null);
  const scene = useRef<HeroSceneHandle | null>(null);
  const callbacks = useRef({ onReady, onFail });

  useEffect(() => {
    // A fresh canvas per mount: a canvas whose context was released cannot be used again.
    const canvas = document.createElement("canvas");
    canvas.className = "h-full w-full";
    host.current?.append(canvas);
    const css = getComputedStyle(document.documentElement);
    const color = (name: string) => css.getPropertyValue(name).trim();
    try {
      scene.current = createHeroScene(canvas, {
        colors: {
          accent: color("--cyan-glow"),
          graphite: color("--graphite"),
          light: color("--on-graphite"),
          brass: color("--gold"),
        },
        maxPixelRatio: maxPixelRatio(),
        onReady: () => callbacks.current.onReady(),
        onFail: () => callbacks.current.onFail(),
      });
    } catch {
      callbacks.current.onFail();
    }
    return () => {
      scene.current?.dispose();
      scene.current = null;
      canvas.remove();
    };
  }, []);

  useEffect(() => {
    scene.current?.setActive(active);
  }, [active]);

  return <div ref={host} className="h-full w-full" />;
}
