"use client";

import { Component, useEffect, useRef, useState, type ReactNode } from "react";
import { Canvas } from "@react-three/fiber";
import { ContactShadows, Environment, Lightformer, OrbitControls } from "@react-three/drei";
import {
  ChevronDown, ChevronLeft, ChevronRight, ChevronUp, Maximize, Minimize, RotateCcw, ZoomIn, ZoomOut,
  type LucideIcon,
} from "lucide-react";
import { Color, NeutralToneMapping } from "three";
import type { OrbitControls as Controls } from "three-stdlib";
import { useInView } from "@/hooks/useInView";
import { cssColor } from "@/lib/cssColor";
import { maxPixelRatio } from "@/lib/webgl";

class SceneBoundary extends Component<{ fallback: ReactNode; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? this.props.fallback : this.props.children;
  }
}

const MIN_DISTANCE = 2.2;
const MAX_DISTANCE = 9;

function zoom(view: Controls, factor: number) {
  const offset = view.object.position.clone().sub(view.target);
  offset.setLength(Math.min(MAX_DISTANCE, Math.max(MIN_DISTANCE, offset.length() * factor)));
  view.object.position.copy(view.target).add(offset);
}

const buttons: { name: string; icon: LucideIcon; change: (view: Controls) => void }[] = [
  { name: "Rotate left", icon: ChevronLeft, change: (view) => view.setAzimuthalAngle(view.getAzimuthalAngle() - 0.4) },
  { name: "Rotate right", icon: ChevronRight, change: (view) => view.setAzimuthalAngle(view.getAzimuthalAngle() + 0.4) },
  { name: "Tilt up", icon: ChevronUp, change: (view) => view.setPolarAngle(view.getPolarAngle() - 0.25) },
  { name: "Tilt down", icon: ChevronDown, change: (view) => view.setPolarAngle(view.getPolarAngle() + 0.25) },
  { name: "Zoom in", icon: ZoomIn, change: (view) => zoom(view, 0.8) },
  { name: "Zoom out", icon: ZoomOut, change: (view) => zoom(view, 1.25) },
  { name: "Reset view", icon: RotateCcw, change: (view) => view.reset() },
];

/** Canvas, studio lighting, camera buttons and fullscreen, shared by the product page's 3D views. */
export function Viewer3DShell({ label, status, children }: {
  label: string;
  /** Text over the canvas, such as loading progress. */
  status?: ReactNode;
  children: ReactNode;
}) {
  const frame = useRef<HTMLDivElement>(null);
  const controls = useRef<Controls>(null);
  const inView = useInView(frame);
  const [touched, setTouched] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);
  const [colors] = useState(() => ({
    light: cssColor("--on-graphite"),
    accent: cssColor("--cyan-glow"),
    room: new Color(cssColor("--on-graphite")).multiplyScalar(0.3),
  }));

  useEffect(() => {
    const update = () => setFullscreen(document.fullscreenElement === frame.current);
    document.addEventListener("fullscreenchange", update);
    return () => document.removeEventListener("fullscreenchange", update);
  }, []);

  function move(change: (view: Controls) => void) {
    const view = controls.current;
    if (!view) return;
    setTouched(true);
    change(view);
    view.update();
  }
  function toggleFullscreen() {
    const change = fullscreen ? document.exitFullscreen() : frame.current?.requestFullscreen();
    change?.catch(() => undefined); // refused by the browser: stay as we are
  }

  return (
    <div ref={frame} role="region" aria-label={label} className="relative h-full w-full bg-muted">
      <SceneBoundary fallback={
        <p role="alert" className="grid h-full place-items-center p-6 text-center text-sm text-foreground">
          The 3D view could not be loaded. The product images are still available.
        </p>
      }>
        <Canvas
          aria-hidden="true"
          dpr={[1, maxPixelRatio()]}
          gl={{ toneMapping: NeutralToneMapping }} // keeps catalogue colours true
          camera={{ position: [2.6, 2.1, 4.2], fov: 36 }}
          frameloop={!inView ? "never" : touched ? "demand" : "always"}
        >
          <ambientLight intensity={0.2} />
          <directionalLight position={[4, 6, 5]} intensity={1.5} />
          {children}
          <ContactShadows position={[0, -0.005, 0]} scale={7} blur={2.2} opacity={0.6} far={2.5} resolution={512} />
          {/* Light panels instead of a preset: presets download an HDR file from a third party. */}
          <Environment resolution={128} frames={1}>
            <color attach="background" args={[colors.room]} />
            <Lightformer intensity={3} color={colors.light} position={[0, 5, 2]} scale={[6, 3, 1]} target={[0, 0, 0]} />
            <Lightformer intensity={2} color={colors.light} position={[5, 2, 4]} scale={[3, 5, 1]} target={[0, 0, 0]} />
            <Lightformer intensity={1.2} color={colors.accent} position={[-5, 2, -3]} scale={[2, 6, 1]} target={[0, 0, 0]} />
          </Environment>
          <OrbitControls
            ref={controls} makeDefault enableDamping enablePan={false}
            enableZoom={fullscreen} // elsewhere the wheel keeps scrolling the page
            autoRotate={!touched} autoRotateSpeed={1.4}
            target={[0, 0.95, 0]} minDistance={MIN_DISTANCE} maxDistance={MAX_DISTANCE}
            maxPolarAngle={Math.PI / 2 - 0.03} onStart={() => setTouched(true)}
          />
        </Canvas>
        {status}
        <div className="absolute inset-x-2 bottom-2 flex flex-wrap justify-center gap-1">
          {buttons.map(({ name, icon: Icon, change }) => (
            <button key={name} type="button" aria-label={name} title={name} onClick={() => move(change)} className="store-icon border border-border bg-surface">
              <Icon size={16} aria-hidden="true" />
            </button>
          ))}
          <button
            type="button" onClick={toggleFullscreen} className="store-icon border border-border bg-surface"
            aria-label={fullscreen ? "Exit fullscreen" : "View fullscreen"} title={fullscreen ? "Exit fullscreen" : "View fullscreen"}
          >
            {fullscreen ? <Minimize size={16} aria-hidden="true" /> : <Maximize size={16} aria-hidden="true" />}
          </button>
        </div>
      </SceneBoundary>
    </div>
  );
}
