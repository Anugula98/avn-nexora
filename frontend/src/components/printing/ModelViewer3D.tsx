"use client";

import React, { useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Grid, OrbitControls } from "@react-three/drei";
import { BoxGeometry, BufferAttribute, BufferGeometry, Color, EdgesGeometry, type Group, type Mesh, type PerspectiveCamera } from "three";
import { toCreasedNormals } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import type { OrbitControls as Controls } from "three-stdlib";
import { CameraButtons, type CameraChange } from "@/components/three/CameraButtons";
import { segment, segments } from "@/components/three/segments";
import { Alert } from "@/components/ui/alert";
import { icons } from "@/components/ui/icons";
import { useInView } from "@/hooks/useInView";
import { cssColor } from "@/lib/cssColor";
import { PrintedMaterial } from "@/lib/three/printedMaterial";
import type { SamplePart } from "@/lib/three/samplePart";
import { loadModel } from "@/lib/three/loadModel";
import type { ParsedModel } from "@/lib/three/modelParser";
import { isWebGLAvailable, maxPixelRatio } from "@/lib/webgl";
import { cn } from "@/lib/utils";
import { distanceToFit } from "@/lib/three/distanceToFit";
import { checkFitsAnyPrinter, type PrinterProfileDto } from "@/services/printing";
import { CutFace } from "./CutFace";

interface ModelViewer3DProps {
  signedUrl: string | null;
  format: "stl" | "3mf" | "obj" | "step" | null;
  scalePercent: number;
  colorHex: string;
  dimensionsMm: { x: number; y: number; z: number } | null;
  fitsAnyPrinter: boolean;
  /** Printer whose build volume is drawn around the model. */
  printer?: PrinterProfileDto | null;
  /** Our own part, shown in place of a customer's file. */
  sample?: SamplePart | null;
  fileName?: string;
  /** Shown on the picture, beside the name of the file. */
  action?: React.ReactNode;
  /** Height of one printed layer; draws the lines. */
  layerMm?: number;
  /** 0 to 1, for the cut face of the sample part. */
  infill?: number;
  /** Named for screen readers. */
  colorName?: string;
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

function ModelMesh({ model, mode, colorHex, danger, linePitch, smooth, cut, infill }: {
  model: ParsedModel;
  mode: ViewMode;
  colorHex: string;
  danger: string;
  linePitch: number;
  /** Rounds the shading of curved walls. Too slow for a big file. */
  smooth: boolean;
  /** Set while the part is open. */
  cut: SamplePart["cut"] | null;
  infill: number;
}) {
  const mesh = useRef<Mesh>(null);
  const geometry = useMemo(() => {
    const result = new BufferGeometry();
    result.setAttribute("position", new BufferAttribute(model.positions, 3));
    result.setAttribute("normal", new BufferAttribute(model.normals, 3));
    return smooth ? toCreasedNormals(result, 0.6) : result;
  }, [model, smooth]);
  const printed = useMemo(() => new PrintedMaterial({ roughness: 0.55, metalness: 0 }), []);
  useEffect(() => () => printed.dispose(), [printed]);
  // The half that is taken away is always the one nearer to the camera, so the cut face can be seen.
  useFrame(({ camera }) => {
    const material = mesh.current?.material;
    if (!mesh.current || !(material instanceof PrintedMaterial)) return;
    material.cutSide = cut ? (mesh.current.worldToLocal(camera.position.clone()).y >= cut.y ? 1 : -1) : 0;
    material.cutY = cut?.y ?? 0;
  });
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
    <>
      <mesh ref={mesh} geometry={geometry}>
        {mode === "solid" ? <primitive object={printed} attach="material" color={colorHex} linePitch={linePitch} /> : (
          <meshStandardMaterial
            key={mode} // vertex colours need a new shader
            color={overhang ? undefined : colorHex} vertexColors={overhang}
            wireframe={mode === "wireframe"} roughness={0.45} metalness={0.15}
          />
        )}
      </mesh>
      {cut && <CutFace cut={cut} colorHex={colorHex} infill={infill} />}
    </>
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

/** Two lights that stay beside the camera, so the side that is seen is never dark. */
function Lights() {
  const group = useRef<Group>(null);
  useFrame(({ camera }) => { group.current?.quaternion.copy(camera.quaternion); });
  return (
    <>
      <ambientLight intensity={0.5} />
      <group ref={group}>
        <directionalLight position={[-45, 62, 64]} intensity={2.7} />
        <directionalLight position={[85, 5, 35]} intensity={0.6} />
      </group>
    </>
  );
}

/** A soft shadow on the floor under the part. */
function Shadow({ radius, strength }: { radius: number; strength: number }) {
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.05, 0]}>
      <circleGeometry args={[radius, 48]} />
      <shaderMaterial
        transparent depthWrite={false}
        vertexShader="varying vec2 vAt; void main() { vAt = uv * 2.0 - 1.0; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }"
        fragmentShader={`varying vec2 vAt; void main() { gl_FragColor = vec4(0.004, 0.02, 0.05, ${strength.toFixed(2)} * (1.0 - smoothstep(0.3, 1.0, length(vAt)))); }`}
      />
    </mesh>
  );
}

/** From the front right, a little above. */
const VIEW_FROM = [0.706, 0.497, -0.504] as const;

/** Frame the scene again when the file or the printer changes, but not while the scale is edited. */
function FitCamera({ x, y, z }: { x: number; y: number; z: number }) {
  const camera = useThree((state) => state.camera) as PerspectiveCamera;
  const controls = useThree((state) => state.controls) as unknown as Controls | null;
  const invalidate = useThree((state) => state.invalidate);
  useEffect(() => {
    if (!controls) return;
    controls.target.set(0, z / 2, 0);
    const away = distanceToFit({ x, y, z }, VIEW_FROM, camera.fov, camera.aspect);
    camera.position.set(away * VIEW_FROM[0], z / 2 + away * VIEW_FROM[1], away * VIEW_FROM[2]);
    controls.update();
    controls.saveState(); // "Reset view" returns here
    invalidate();
  }, [camera, controls, invalidate, x, y, z]);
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
  sample = null,
  fileName = "",
  action,
  layerMm = 0,
  infill = 0.2,
  colorName = "",
}: ModelViewer3DProps) {
  const webglSupported = useSyncExternalStore(
    emptySubscribe,
    () => isWebGLAvailable(),
    () => true
  );
  const loaded = useLoadedModel(webglSupported && !sample ? signedUrl : null, format);
  const model: LoadState = sample ? { model: sample.model, failed: false } : loaded;
  const frame = useRef<HTMLDivElement>(null);
  const controls = useRef<Controls>(null);
  const [mode, setMode] = useState<ViewMode>("solid");
  const [open, setOpen] = useState(false);
  const cutOpen = open && mode === "solid" && !!sample;

  const top = (
    <div className="pg-stage-top">
      <span className="pg-stage-name">{fileName || "3D model"}</span>
      {action}
    </div>
  );

  if (!sample && (!signedUrl || !format || format === "step")) {
    return (
      <div
        role="region"
        aria-label="3D model preview"
        className="pg-box pg-stage pg-canvas flex flex-col items-center justify-center gap-3 p-6 pt-20 text-center"
      >
        {top}
        <icons.model size={24} className="text-primary" aria-hidden="true" />
        <p className="max-w-[26rem] font-medium">
          {format === "step"
            ? "Our engineers check STEP files by hand. A 3D preview is available for STL, 3MF and OBJ files."
            : "The 3D preview is not ready. Your file is saved."}
        </p>
      </div>
    );
  }

  if (!webglSupported) {
    return (
      <div
        role="region"
        aria-label="3D model preview fallback"
        className="pg-box pg-stage pg-canvas flex flex-col items-center justify-center p-6 pt-20 text-center"
      >
        {top}
        <p className="text-sm font-semibold text-foreground">
          3D preview unavailable (WebGL is disabled in this browser)
        </p>
        {dimensionsMm && (
          <p className="mt-2 text-sm text-muted-foreground">
            Scaled dimensions: {dimensionsMm.x} × {dimensionsMm.y} × {dimensionsMm.z} mm
          </p>
        )}
        {!fitsAnyPrinter && (
          <p className="mt-2 text-sm font-medium text-danger">
            Too big for all our printers.
          </p>
        )}
      </div>
    );
  }

  const fitsPrinter = !printer || checkFitsAnyPrinter(dimensionsMm, [printer]);
  function move(change: CameraChange) {
    if (!controls.current) return;
    change(controls.current);
    controls.current.update();
  }

  return (
    <>
      <div
        ref={frame}
        role="region"
        aria-label="Interactive 3D model viewer"
        className="pg-box pg-stage pg-canvas"
      >
        <p className="sr-only">
          {[sample ? "Sample part" : fileName, colorName && `in ${colorName.toLowerCase()}`].filter(Boolean).join(" ")}
          {cutOpen && ", cut open to show the infill"}
        </p>
        <ViewerCanvas
          frame={frame} controls={controls} model={model.model} mode={mode} colorHex={colorHex}
          scalePercent={scalePercent} printer={printer} dimensionsMm={dimensionsMm} fitsPrinter={fitsPrinter}
          layerMm={layerMm} infill={infill} smooth={!!sample} cut={cutOpen ? sample.cut : null}
        />
        {top}
        {!model.model && !model.failed && (
          <p role="status" className="absolute inset-x-3 top-20 text-center text-muted-foreground">
            Reading the model…
          </p>
        )}
        {model.failed && (
          <div className="pg-stage-message">
            <Alert>The 3D preview could not be loaded. Your file is saved, and the size below is still right.</Alert>
          </div>
        )}
        {!model.failed && (!fitsAnyPrinter || !fitsPrinter) && (
          <p className="pg-stage-message px-3 py-2 text-sm font-semibold text-danger">
            {fitsAnyPrinter ? `Too big for ${printer?.name}` : "Too big for our printers"}
          </p>
        )}
        <div className="pg-stage-bar">
          <button type="button" className="pg-tool" aria-label="Turn left" onClick={() => move((view) => view.setAzimuthalAngle(view.getAzimuthalAngle() - 0.4))}>
            <icons.turnLeft size={20} aria-hidden="true" />
          </button>
          <button type="button" className="pg-tool" aria-label="Turn right" onClick={() => move((view) => view.setAzimuthalAngle(view.getAzimuthalAngle() + 0.4))}>
            <icons.turnRight size={20} aria-hidden="true" />
          </button>
          {sample && (
            <button type="button" className="pg-tool" aria-pressed={cutOpen} onClick={() => { setOpen(!cutOpen); setMode("solid"); }}>
              {cutOpen ? "Close the part" : "Cut open"}
            </button>
          )}
          <span>Drag to turn</span>
        </div>
      </div>
      <details className="pg-more">
        <summary>More ways to look at it<icons.down size={20} aria-hidden="true" /></summary>
        <div>
        <div role="group" aria-label="Model display" className={cn(segments, "justify-self-start")}>
          {viewModes.map((item) => (
            <button
              key={item.mode} type="button" aria-pressed={mode === item.mode} onClick={() => setMode(item.mode)}
              className={segment(mode === item.mode)}
            >
              {item.label}
            </button>
          ))}
        </div>
        {mode === "overhang" && (
          <p className="text-sm text-muted-foreground">
            Red faces lean more than 45° past vertical and usually need supports.
          </p>
        )}
        <div className="flex"><CameraButtons onChange={move} /></div>
        </div>
      </details>
    </>
  );
}

function ViewerCanvas({ frame, controls, model, mode, colorHex, scalePercent, printer, dimensionsMm, fitsPrinter, layerMm, infill, smooth, cut }: {
  frame: React.RefObject<HTMLDivElement | null>;
  controls: React.RefObject<Controls | null>;
  model: ParsedModel | null;
  mode: ViewMode;
  colorHex: string;
  scalePercent: number;
  printer: PrinterProfileDto | null;
  dimensionsMm: Size | null;
  fitsPrinter: boolean;
  layerMm: number;
  infill: number;
  smooth: boolean;
  cut: SamplePart["cut"] | null;
}) {
  const inView = useInView(frame);
  const [colors] = useState(() => ({
    accent: cssColor("--accent-primary"), danger: cssColor("--danger"), grid: cssColor("--border-subtle"),
    shadow: document.documentElement.classList.contains("dark") ? 0.5 : 0.2,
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
  const framed = volume ?? size ?? { x: reach, y: reach, z: 0 };

  return (
    <Canvas
      aria-hidden="true" flat dpr={[1, maxPixelRatio()]} frameloop={inView ? "demand" : "never"}
      camera={{ position: [120, 90, 120], fov: 45, near: 0.5, far: 20000 }}
    >
      <Lights />
      {volume ? (
        <Grid
          args={[volume.x, volume.y]} position={[0, -0.05, 0]}
          cellSize={10} sectionSize={50} cellColor={colors.grid} sectionColor={colors.grid} fadeDistance={reach * 5}
        />
      ) : size && <Shadow radius={Math.hypot(size.x, size.y) * factor * 0.68} strength={colors.shadow} />}
      {/* Print files are Z up, like the printer and the fit check; three.js is Y up. */}
      <group rotation={[-Math.PI / 2, 0, 0]}>
        {volume && volume.x > 0 && volume.y > 0 && volume.z > 0 && (
          <OutlinedBox size={volume} color={fitsPrinter ? colors.accent : colors.danger} fill />
        )}
        {model && (
          // Scaling from the bed, not the model's centre, keeps it standing on the plate.
          <group scale={factor} rotation={[0, 0, turned ? Math.PI / 2 : 0]}>
            <ModelMesh
              model={model} mode={mode} colorHex={colorHex || colors.accent} danger={colors.danger}
              linePitch={layerMm * 4 / factor} smooth={smooth} cut={cut} infill={infill}
            />
            {!fitsPrinter && <OutlinedBox size={model.size} color={colors.danger} />}
          </group>
        )}
      </group>
      <OrbitControls ref={controls} makeDefault enableDamping enablePan={false} minDistance={reach * 0.2} maxDistance={reach * 12} />
      <FitCamera x={framed.x} y={framed.y} z={framed.z} />
    </Canvas>
  );
}
