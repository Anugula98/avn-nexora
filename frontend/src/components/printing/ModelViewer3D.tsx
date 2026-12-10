"use client";

import React, { useEffect, useState, useSyncExternalStore } from "react";
import { Canvas } from "@react-three/fiber";
import { Grid, OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import { STLLoader } from "three/examples/jsm/loaders/STLLoader.js";
import { OBJLoader } from "three/examples/jsm/loaders/OBJLoader.js";
import { ThreeMFLoader } from "three/examples/jsm/loaders/3MFLoader.js";

interface ModelViewer3DProps {
  signedUrl: string | null;
  format: "stl" | "3mf" | "obj" | "step" | null;
  scalePercent: number;
  colorHex: string;
  dimensionsMm: { x: number; y: number; z: number } | null;
  fitsAnyPrinter: boolean;
}

export function isWebGLAvailable(): boolean {
  if (typeof window === "undefined") return false;
  try {
    const canvas = document.createElement("canvas");
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext("webgl") || canvas.getContext("experimental-webgl"))
    );
  } catch {
    return false;
  }
}

type LoadState = { object: THREE.Object3D | null; failed: boolean };

/** Fetch and parse the model outside the canvas, so a failure can be shown as page text. */
function useLoadedModel(
  signedUrl: string | null,
  format: ModelViewer3DProps["format"],
  colorHex: string
): LoadState {
  const [state, setState] = useState<LoadState & { key: string }>({
    object: null,
    failed: false,
    key: "",
  });
  const key = `${signedUrl}|${format}|${colorHex}`;

  useEffect(() => {
    if (!signedUrl || !format || format === "step") return;
    let cancelled = false;

    async function load(): Promise<THREE.Object3D> {
      const response = await fetch(signedUrl as string, { credentials: "include" });
      if (!response.ok) throw new Error(`Model request failed (${response.status})`);
      const buffer = await response.arrayBuffer();

      let loadedObj: THREE.Object3D;
      if (format === "stl") {
        const geometry = new STLLoader().parse(buffer);
        geometry.center();
        const material = new THREE.MeshStandardMaterial({
          color: colorHex || "#06B6D4",
          roughness: 0.45,
          metalness: 0.15,
        });
        loadedObj = new THREE.Mesh(geometry, material);
      } else if (format === "obj") {
        const text = new TextDecoder().decode(buffer);
        loadedObj = new OBJLoader().parse(text);
        loadedObj.traverse((child) => {
          if (child instanceof THREE.Mesh) {
            child.material = new THREE.MeshStandardMaterial({
              color: colorHex || "#06B6D4",
              roughness: 0.45,
              metalness: 0.15,
            });
          }
        });
      } else {
        loadedObj = new ThreeMFLoader().parse(buffer);
      }

      // Normalize initial camera fit by centering bounding box on grid
      const box = new THREE.Box3().setFromObject(loadedObj);
      if (box.isEmpty()) throw new Error("Model contains no geometry");
      const center = box.getCenter(new THREE.Vector3());
      loadedObj.position.sub(center);
      loadedObj.position.y += (box.max.y - box.min.y) / 2;
      return loadedObj;
    }

    load().then(
      (object) => {
        if (!cancelled) setState({ object, failed: false, key });
      },
      () => {
        if (!cancelled) setState({ object: null, failed: true, key });
      }
    );

    return () => {
      cancelled = true;
    };
  }, [signedUrl, format, colorHex, key]);

  // A result for an earlier file is never shown for the current one.
  return state.key === key ? state : { object: null, failed: false };
}

function LoadedModel({ object, scalePercent }: { object: THREE.Object3D; scalePercent: number }) {
  const factor = Math.max(0.05, scalePercent / 100);
  return <primitive object={object} scale={[factor, factor, factor]} />;
}

const emptySubscribe = () => () => {};

export function ModelViewer3D({
  signedUrl,
  format,
  scalePercent,
  colorHex,
  dimensionsMm,
  fitsAnyPrinter,
}: ModelViewer3DProps) {
  const webglSupported = useSyncExternalStore(
    emptySubscribe,
    () => isWebGLAvailable(),
    () => true
  );
  const model = useLoadedModel(webglSupported ? signedUrl : null, format, colorHex);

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
          <p className="mt-2 text-sm font-medium text-red-600 dark:text-red-400">
            Exceeds all registered printer build volumes.
          </p>
        )}
      </div>
    );
  }

  return (
    <div
      role="region"
      aria-label="Interactive 3D model viewer"
      className="relative h-72 sm:h-96 w-full overflow-hidden rounded-lg border border-border bg-surface"
    >
      <Canvas camera={{ position: [120, 90, 120], fov: 45 }}>
        <ambientLight intensity={0.7} />
        <directionalLight position={[100, 150, 100]} intensity={1.1} />
        <directionalLight position={[-100, -50, -100]} intensity={0.4} />
        <Grid args={[350, 350]} cellSize={10} sectionSize={50} fadeDistance={450} />
        {model.object && <LoadedModel object={model.object} scalePercent={scalePercent} />}
        <OrbitControls makeDefault enableDamping />
      </Canvas>
      {model.failed && (
        <div
          role="alert"
          className="absolute inset-x-3 top-3 rounded border border-red-500/40 bg-background/95 px-3 py-2 text-sm text-red-600 dark:text-red-400"
        >
          Could not load the 3D preview. Your file is saved; the dimensions below are still accurate.
        </div>
      )}
      {dimensionsMm && (
        <div className="pointer-events-none absolute bottom-3 left-3 rounded bg-background/90 px-3 py-1.5 text-xs font-medium text-foreground shadow border border-border">
          {dimensionsMm.x} × {dimensionsMm.y} × {dimensionsMm.z} mm
          {!fitsAnyPrinter && (
            <span className="ml-2 font-semibold text-red-600 dark:text-red-400">
              • Exceeds build volume
            </span>
          )}
        </div>
      )}
    </div>
  );
}
