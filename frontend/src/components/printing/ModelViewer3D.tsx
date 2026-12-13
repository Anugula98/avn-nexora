"use client";

import React, { useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { Canvas, useThree } from "@react-three/fiber";
import { Grid, OrbitControls } from "@react-three/drei";
import { BoxGeometry, BufferAttribute, BufferGeometry, Color, EdgesGeometry, type PerspectiveCamera } from "three";
import type { OrbitControls as Controls } from "three-stdlib";
import { CameraButtons } from "@/components/three/CameraButtons";
import { useInView } from "@/hooks/useInView";
import { cssColor } from "@/lib/cssColor";
import { loadModel } from "@/lib/three/loadModel";
import type { ParsedModel } from "@/lib/three/modelParser";
import { isWebGLAvailable, maxPixelRatio } from "@/lib/webgl";
import { checkFitsAnyPrinter, type PrinterProfileDto } from "@/services/printing";

interface ModelViewer3DProps {
  signedUrl: string | null;
  format: "stl" | "3mf" | "obj" | "step" | null;
  scalePercent: number;
  colorHex: string;
  dimensionsMm: { x: number; y: number; z: number } | null;
  fitsAnyPrinter: boolean;
  /** Printer whose build volume is drawn around the model. */
  printer?: PrinterProfileDto | null;
}

type ViewMode = "solid" | "overhang" | "wireframe";
const viewModes: { mode: ViewMode; label: string }[] = [
  { mode: "solid", label: "Solid" },
  { mode: "overhang", label: "Overhangs" },
  { mode: "wireframe", label: "Wireframe" },
];
type Size = { x: number; y: number; z: number };

type LoadState = { model: ParsedModel | null; failed: boolean };

/** Fetch and parse the model outside the canvas, so a failure can be shown as page text. */
function useLoadedModel(signedUrl: string | null, format: ModelViewer3DProps["format"]): LoadState {
  const [state, setState] = useState<LoadState & { key: string }>({ model: null, failed: false, key: "" });
  const key = `${signedUrl}|${format}`;

  useEffect(() => {
    if (!signedUrl || !format || format === "step") return;
    const controller = new AbortController();
    loadModel(signedUrl, format, controller.signal).then(
      (model) => {
        if (!controller.signal.aborted) setState({ model, failed: false, key });
      },
      () => {
        if (!controller.signal.aborted) setState({ model: null, failed: true, key });
      }
    );
    return () => controller.abort();
  }, [signedUrl, format, key]);

  // A result for an earlier file is never shown for the current one.
  return state.key === key ? state : { model: null, failed: false };
}

function ModelMesh({ model, mode, colorHex, danger }: {
  model: ParsedModel;
  mode: ViewMode;
  colorHex: string;
  danger: string;
}) {
  const geometry = useMemo(() => {
    const result = new BufferGeometry();
    result.setAttribute("position", new BufferAttribute(model.positions, 3));
    result.setAttribute("normal", new BufferAttribute(model.normals, 3));
    return result;
  }, [model]);
  useEffect(() => () => geometry.dispose(), [geometry]);

  // Overhanging faces are painted through vertex colours; the rest keep the material's colour.
  useLayoutEffect(() => {
    if (mode !== "overhang") return;
    const normal = new Color(colorHex);
    const marked = new Color(danger);
    const colors = new Float32Array(model.positions.length);
    for (let i = 0; i < model.overhang.length; i += 1) {
      (model.overhang[i] ? marked : normal).toArray(colors, i * 3);
    }
    geometry.setAttribute("color", new BufferAttribute(colors, 3));
  }, [geometry, model, mode, colorHex, danger]);

  const overhang = mode === "overhang";
  return (
    <mesh geometry={geometry}>
      <meshStandardMaterial
        key={mode} // vertex colours need a new shader
        color={overhang ? undefined : colorHex} vertexColors={overhang}
        wireframe={mode === "wireframe"} roughness={0.45} metalness={0.15}
      />
    </mesh>
  );
}

/** Box outline standing on the bed (Z up), with an optional translucent body. */
function OutlinedBox({ size, color, fill = false }: { size: Size; color: string; fill?: boolean }) {
  const { x, y, z } = size;
  const [box, edges] = useMemo(() => {
    const shape = new BoxGeometry(x, y, z);
    return [shape, new EdgesGeometry(shape)];
  }, [x, y, z]);
  useEffect(() => () => {
    box.dispose();
    edges.dispose();
  }, [box, edges]);
  return (
    <group position={[0, 0, z / 2]}>
      <lineSegments geometry={edges}><lineBasicMaterial color={color} /></lineSegments>
      {fill && (
        <mesh geometry={box}>
          <meshBasicMaterial color={color} transparent opacity={0.07} depthWrite={false} />
        </mesh>
      )}
    </group>
  );
}

/** Frame the scene again when the file or the printer changes, but not while the scale is edited. */
function FitCamera({ reach }: { reach: number }) {
  const camera = useThree((state) => state.camera) as PerspectiveCamera;
  const controls = useThree((state) => state.controls) as unknown as Controls | null;
  const invalidate = useThree((state) => state.invalidate);
  useEffect(() => {
    if (!controls) return;
    controls.target.set(0, reach * 0.3, 0);
    camera.position.set(reach * 1.05, reach * 1.05, reach * 1.35);
    controls.update();
    controls.saveState(); // "Reset view" returns here
    invalidate();
  }, [camera, controls, invalidate, reach]);
  return null;
}

const emptySubscribe = () => () => {};

export function ModelViewer3D({
  signedUrl,
  format,
  scalePercent,
  colorHex,
  dimensionsMm,
  fitsAnyPrinter,
  printer = null,
}: ModelViewer3DProps) {
  const webglSupported = useSyncExternalStore(
    emptySubscribe,
    () => isWebGLAvailable(),
    () => true
  );
  const model = useLoadedModel(webglSupported ? signedUrl : null, format);
  const frame = useRef<HTMLDivElement>(null);
  const controls = useRef<Controls>(null);
  const [mode, setMode] = useState<ViewMode>("solid");

  if (!signedUrl || !format || format === "step") {
    return (
      <div
        role="region"
        aria-label="3D model preview"
        className="flex h-72 sm:h-96 flex-col items-center justify-center rounded-lg border border-dashed border-border bg-muted/40 p-6 text-center"
      >
        <p className="text-sm font-medium text-foreground">
          {format === "step"
            ? "STEP files are stored for manual engineering review. 3D browser preview is available for STL, 3MF, and OBJ."
            : "Upload a .stl, .3mf, or .obj file to preview it in 3D."}
        </p>
      </div>
    );
  }

  if (!webglSupported) {
    return (
      <div
        role="region"
        aria-label="3D model preview fallback"
        className="flex h-72 sm:h-96 flex-col items-center justify-center rounded-lg border border-border bg-muted/40 p-6 text-center"
      >
        <p className="text-sm font-semibold text-foreground">
          3D preview unavailable (WebGL is disabled in this browser)
        </p>
        {dimensionsMm && (
          <p className="mt-2 text-sm text-muted-foreground">
            Scaled dimensions: {dimensionsMm.x} × {dimensionsMm.y} × {dimensionsMm.z} mm
          </p>
        )}
        {!fitsAnyPrinter && (
          <p className="mt-2 text-sm font-medium text-red-700 dark:text-red-400">
            Exceeds all registered printer build volumes.
          </p>
        )}
      </div>
    );
  }

  const fitsPrinter = !printer || checkFitsAnyPrinter(dimensionsMm, [printer]);

  return (
    <div className="space-y-2">
      <div
        ref={frame}
        role="region"
        aria-label="Interactive 3D model viewer"
        className="relative h-72 sm:h-96 w-full overflow-hidden rounded-lg border border-border bg-surface"
      >
        <ViewerCanvas
          frame={frame} controls={controls} model={model.model} mode={mode} colorHex={colorHex}
          scalePercent={scalePercent} printer={printer} dimensionsMm={dimensionsMm} fitsPrinter={fitsPrinter}
        />
        {!model.model && !model.failed && (
          <p role="status" className="absolute inset-x-3 top-3 text-center text-sm text-muted-foreground">
            Reading the model…
          </p>
        )}
        {model.failed && (
          <div
            role="alert"
            className="absolute inset-x-3 top-3 rounded border border-red-500/40 bg-background/95 px-3 py-2 text-sm text-red-700 dark:text-red-400"
          >
            Could not load the 3D preview. Your file is saved; the dimensions below are still accurate.
          </div>
        )}
        {dimensionsMm && (
          <div className="pointer-events-none absolute bottom-3 left-3 rounded bg-background/90 px-3 py-1.5 text-xs font-medium text-foreground shadow border border-border">
            {dimensionsMm.x} × {dimensionsMm.y} × {dimensionsMm.z} mm
            {(!fitsAnyPrinter || !fitsPrinter) && (
              <span className="ml-2 font-semibold text-red-700 dark:text-red-400">
                • {fitsAnyPrinter ? `Too big for ${printer?.name}` : "Exceeds build volume"}
              </span>
            )}
          </div>
        )}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div role="group" aria-label="Model display" className="inline-flex rounded-md border border-border p-0.5 text-xs">
          {viewModes.map((item) => (
            <button
              key={item.mode} type="button" aria-pressed={mode === item.mode} onClick={() => setMode(item.mode)}
              className={`rounded px-2.5 py-1.5 font-medium ${
                mode === item.mode ? "bg-primary text-primary-foreground" : "text-muted-foreground"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
        <CameraButtons
          onChange={(change) => {
            if (!controls.current) return;
            change(controls.current);
            controls.current.update();
          }}
        />
      </div>
      {mode === "overhang" && (
        <p className="text-xs text-muted-foreground">
          Red faces lean more than 45° past vertical and usually need supports.
        </p>
      )}
    </div>
  );
}

function ViewerCanvas({ frame, controls, model, mode, colorHex, scalePercent, printer, dimensionsMm, fitsPrinter }: {
  frame: React.RefObject<HTMLDivElement | null>;
  controls: React.RefObject<Controls | null>;
  model: ParsedModel | null;
  mode: ViewMode;
  colorHex: string;
  scalePercent: number;
  printer: PrinterProfileDto | null;
  dimensionsMm: Size | null;
  fitsPrinter: boolean;
}) {
  const inView = useInView(frame);
  const [colors] = useState(() => ({
    accent: cssColor("--accent-primary"), danger: cssColor("--danger"), grid: cssColor("--border-subtle"),
  }));
  const factor = Math.max(0.05, scalePercent / 100);
  const size = model?.size;
  const volume = printer && {
    x: printer.build_volume_x_mm, y: printer.build_volume_y_mm, z: printer.build_volume_z_mm,
  };
  // The fit check also accepts the model turned by 90° on the bed, so draw it that way round.
  const turned = Boolean(
    volume && dimensionsMm && fitsPrinter && (dimensionsMm.x > volume.x || dimensionsMm.y > volume.y)
  );
  const reach = Math.max(
    ...(volume ? [volume.x, volume.y, volume.z] : []),
    ...(size ? [size.x, size.y, size.z] : []),
    ...(volume || size ? [] : [150])
  );

  return (
    <Canvas
      aria-hidden="true" dpr={[1, maxPixelRatio()]} frameloop={inView ? "demand" : "never"}
      camera={{ position: [120, 90, 120], fov: 45, near: 0.5, far: 20000 }}
    >
      <ambientLight intensity={0.7} />
      <directionalLight position={[100, 150, 100]} intensity={1.1} />
      <directionalLight position={[-100, -50, -100]} intensity={0.4} />
      <Grid
        args={[volume?.x ?? 350, volume?.y ?? 350]} position={[0, -0.05, 0]}
        cellSize={10} sectionSize={50} cellColor={colors.grid} sectionColor={colors.grid} fadeDistance={reach * 5}
      />
      {/* Print files are Z up, like the printer and the fit check; three.js is Y up. */}
      <group rotation={[-Math.PI / 2, 0, 0]}>
        {volume && volume.x > 0 && volume.y > 0 && volume.z > 0 && (
          <OutlinedBox size={volume} color={fitsPrinter ? colors.accent : colors.danger} fill />
        )}
        {model && (
          // Scaling from the bed, not the model's centre, keeps it standing on the plate.
          <group scale={factor} rotation={[0, 0, turned ? Math.PI / 2 : 0]}>
            <ModelMesh model={model} mode={mode} colorHex={colorHex || colors.accent} danger={colors.danger} />
            {!fitsPrinter && <OutlinedBox size={model.size} color={colors.danger} />}
          </group>
        )}
      </group>
      <OrbitControls ref={controls} makeDefault enableDamping minDistance={reach * 0.2} maxDistance={reach * 12} />
      <FitCamera reach={reach} />
    </Canvas>
  );
}
