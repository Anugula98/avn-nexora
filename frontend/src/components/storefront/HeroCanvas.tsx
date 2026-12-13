"use client";

import { useEffect, useRef } from "react";
import { cssColor } from "@/lib/cssColor";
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
    try {
      scene.current = createHeroScene(canvas, {
        colors: {
          accent: cssColor("--cyan-glow"),
          graphite: cssColor("--graphite"),
          light: cssColor("--on-graphite"),
          brass: cssColor("--gold"),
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
