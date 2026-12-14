"use client";

import type { ReactNode } from "react";
import {
  ChevronDown, ChevronLeft, ChevronRight, ChevronUp, RotateCcw, ZoomIn, ZoomOut, type LucideIcon,
} from "lucide-react";
import type { OrbitControls as Controls } from "three-stdlib";

export type CameraChange = (view: Controls) => void;

function zoom(view: Controls, factor: number) {
  const offset = view.object.position.clone().sub(view.target);
  const distance = offset.length() * factor;
  offset.setLength(Math.min(view.maxDistance, Math.max(view.minDistance, distance)));
  view.object.position.copy(view.target).add(offset);
}

const buttons: { name: string; icon: LucideIcon; change: CameraChange }[] = [
  { name: "Rotate left", icon: ChevronLeft, change: (view) => view.setAzimuthalAngle(view.getAzimuthalAngle() - 0.4) },
  { name: "Rotate right", icon: ChevronRight, change: (view) => view.setAzimuthalAngle(view.getAzimuthalAngle() + 0.4) },
  { name: "Tilt up", icon: ChevronUp, change: (view) => view.setPolarAngle(view.getPolarAngle() - 0.25) },
  { name: "Tilt down", icon: ChevronDown, change: (view) => view.setPolarAngle(view.getPolarAngle() + 0.25) },
  { name: "Zoom in", icon: ZoomIn, change: (view) => zoom(view, 0.8) },
  { name: "Zoom out", icon: ZoomOut, change: (view) => zoom(view, 1.25) },
  { name: "Reset view", icon: RotateCcw, change: (view) => view.reset() },
];

/** Keyboard and screen-reader access to everything dragging and the wheel do. */
export function CameraButtons({ onChange, children }: {
  onChange: (change: CameraChange) => void;
  children?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap justify-center gap-1">
      {buttons.map(({ name, icon: Icon, change }) => (
        <button
          key={name} type="button" aria-label={name} title={name}
          onClick={() => onChange(change)} className="store-icon !h-9 !w-9 border border-border bg-surface"
        >
          <Icon size={16} aria-hidden="true" />
        </button>
      ))}
      {children}
    </div>
  );
}
