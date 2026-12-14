"use client";

import { Suspense, useEffect, useMemo } from "react";
import { useGLTF, useProgress } from "@react-three/drei";
import { Box3, Mesh, Texture, Vector3, type Material, type Object3D } from "three";
import { Viewer3DShell } from "./Viewer3DShell";

// Served from public/draco, so the decoder does not come from a third-party CDN.
const DRACO_DECODER = "/draco/";
const VIEW_HEIGHT = 2;

function disposeModel(scene: Object3D) {
  scene.traverse((child) => {
    if (!(child instanceof Mesh)) return;
    child.geometry.dispose();
    for (const material of [child.material].flat() as Material[]) {
      for (const value of Object.values(material)) if (value instanceof Texture) value.dispose();
      material.dispose();
    }
  });
}

function Model({ url }: { url: string }) {
  const { scene } = useGLTF(url, DRACO_DECODER);
  // Whatever its units and origin, stand the model on the floor at a fixed size.
  const placement = useMemo(() => {
    const box = new Box3().setFromObject(scene);
    const size = box.getSize(new Vector3());
    const centre = box.getCenter(new Vector3());
    const scale = VIEW_HEIGHT / Math.max(size.x, size.y, size.z, 1e-6);
    return { scale, position: [-centre.x * scale, -box.min.y * scale, -centre.z * scale] as const };
  }, [scene]);

  useEffect(() => () => {
    useGLTF.clear(url);
    disposeModel(scene);
  }, [scene, url]);

  return (
    <group scale={placement.scale} position={[...placement.position]}>
      <primitive object={scene} />
    </group>
  );
}

function LoadingStatus() {
  const { active, progress } = useProgress();
  if (!active) return null;
  return (
    <p role="status" className="absolute left-3 top-3 rounded border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground">
      Loading 3D model… {Math.round(progress)}%
    </p>
  );
}

export default function ProductViewer3D({ url, name }: { url: string; name: string }) {
  return (
    <Viewer3DShell label={`3D view of ${name}`} status={<LoadingStatus />}>
      <Suspense fallback={null}><Model key={url} url={url} /></Suspense>
    </Viewer3DShell>
  );
}
