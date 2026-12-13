"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import dynamic from "next/dynamic";
import { Pause, Play } from "lucide-react";
import { useInView } from "@/hooks/useInView";
import { canRunDecorative3D } from "@/lib/webgl";

const HeroCanvas = dynamic(() => import("./HeroCanvas"), { ssr: false });

/** Run once the page has loaded and the main thread is idle. Returns a cancel function. */
function whenIdle(run: () => void): () => void {
  let idle = 0;
  let timer = 0;
  const schedule = () => {
    // Safari has no requestIdleCallback.
    if (typeof window.requestIdleCallback === "function") {
      idle = window.requestIdleCallback(run, { timeout: 4000 });
    } else {
      timer = window.setTimeout(run, 1200);
    }
  };
  if (document.readyState === "complete") schedule();
  else window.addEventListener("load", schedule, { once: true });
  return () => {
    window.removeEventListener("load", schedule);
    if (idle) window.cancelIdleCallback(idle);
    window.clearTimeout(timer);
  };
}

/**
 * Plays the procedural printer over the hero image. The image (`children`) is always rendered: it
 * is the LCP element, the poster while 3D loads, and the fallback where 3D does not run.
 */
export function Hero3D({ children }: { children: ReactNode }) {
  const frame = useRef<HTMLDivElement>(null);
  const inView = useInView(frame);
  const [state, setState] = useState<"waiting" | "loading" | "playing" | "off">("waiting");
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (state !== "waiting" || !inView) return;
    return whenIdle(() => setState(canRunDecorative3D() ? "loading" : "off"));
  }, [state, inView]);

  return (
    <div ref={frame} className="store-hero-media" data-hero3d={state}>
      {children}
      {(state === "loading" || state === "playing") && (
        <div className="store-hero-canvas" aria-hidden="true">
          <HeroCanvas
            active={inView && !paused}
            onReady={() => setState("playing")}
            onFail={() => setState("off")}
          />
        </div>
      )}
      {state === "playing" && (
        <button
          type="button"
          className="store-hero-toggle"
          onClick={() => setPaused(!paused)}
          aria-label={paused ? "Play animation" : "Pause animation"}
        >
          {paused ? <Play size={16} aria-hidden="true" /> : <Pause size={16} aria-hidden="true" />}
        </button>
      )}
    </div>
  );
}
