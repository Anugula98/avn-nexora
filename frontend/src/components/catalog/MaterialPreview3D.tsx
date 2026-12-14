"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import {
  Color, ExtrudeGeometry, LatheGeometry, MathUtils, Path, Shape, Vector2, type MeshPhysicalMaterial,
} from "three";
import type { Finish } from "@/lib/filament";
import { cssColor } from "@/lib/cssColor";
import { Viewer3DShell } from "./Viewer3DShell";

interface MaterialProps {
  colour: string;
  finish: Finish;
}

/** Material that eases to a new colour and finish instead of jumping. */
function EasedMaterial({ colour, finish, clear = false }: MaterialProps & { clear?: boolean }) {
  const material = useRef<MeshPhysicalMaterial>(null);
  const invalidate = useThree((state) => state.invalidate);
  const target = useMemo(() => new Color(colour), [colour]);
  const [initial] = useState({ colour, finish });

  useEffect(() => invalidate(), [invalidate, target, finish]);
  useFrame((_, delta) => {
    const current = material.current;
    if (!current) return;
    const step = 1 - Math.exp(-6 * Math.min(delta, 0.1));
    current.color.lerp(target, step);
    current.roughness = MathUtils.lerp(current.roughness, finish.roughness, step);
    current.metalness = MathUtils.lerp(current.metalness, finish.metalness, step);
    const gap =
      Math.abs(current.color.r - target.r) + Math.abs(current.color.g - target.g) +
      Math.abs(current.color.b - target.b) + Math.abs(current.roughness - finish.roughness) +
      Math.abs(current.metalness - finish.metalness);
    if (gap > 0.004) invalidate(); // the canvas draws on demand once it stops rotating
  });

  return (
    <meshPhysicalMaterial
      ref={material} color={initial.colour}
      roughness={initial.finish.roughness} metalness={initial.finish.metalness}
      clearcoat={clear ? 1 : 0} clearcoatRoughness={0.1}
    />
  );
}

/** Filament wound on the hub: one rounded ridge per turn. */
function createWinding() {
  const turns = 22;
  const half = 0.36;
  const points = [new Vector2(0.34, -half)];
  for (let i = 0; i <= turns * 6; i += 1) {
    const ridge = Math.abs(Math.sin((i / 6) * Math.PI));
    points.push(new Vector2(0.83 + ridge * 0.025, -half + (i / (turns * 6)) * half * 2));
  }
  points.push(new Vector2(0.34, half));
  return new LatheGeometry(points, 96);
}

function createFlange() {
  const shape = new Shape().absarc(0, 0, 1, 0, Math.PI * 2);
  shape.holes.push(new Path().absarc(0, 0, 0.27, 0, Math.PI * 2, true));
  for (let i = 0; i < 6; i += 1) {
    const angle = (i / 6) * Math.PI * 2;
    shape.holes.push(
      new Path().absarc(Math.cos(angle) * 0.62, Math.sin(angle) * 0.62, 0.17, 0, Math.PI * 2, true)
    );
  }
  return new ExtrudeGeometry(shape, {
    depth: 0.05, bevelThickness: 0.015, bevelSize: 0.015, bevelSegments: 2, curveSegments: 48,
  });
}

function Spool(props: MaterialProps) {
  const [winding] = useState(createWinding);
  const [flange] = useState(createFlange);
  const [core] = useState(() => ({ body: cssColor("--graphite"), light: cssColor("--on-graphite") }));
  const frame = useMemo(() => new Color(core.body).lerp(new Color(core.light), 0.12), [core]);
  useEffect(() => () => { winding.dispose(); flange.dispose(); }, [winding, flange]);
  return (
    <group position={[0, 1.015, 0]} rotation={[0, -0.5, 0]}>
      <mesh geometry={winding} rotation={[Math.PI / 2, 0, 0]}><EasedMaterial {...props} /></mesh>
      {[-0.43, 0.38].map((z) => (
        <mesh key={z} geometry={flange} position={[0, 0, z]}>
          <meshStandardMaterial color={frame} roughness={0.3} transparent opacity={0.55} depthWrite={false} />
        </mesh>
      ))}
    </group>
  );
}

function createBottle() {
  const outline = [[0, 0], [0.62, 0], [0.68, 0.05], [0.68, 1.35], [0.64, 1.48], [0.3, 1.62], [0.28, 1.72], [0, 1.72]];
  return new LatheGeometry(outline.map(([x, y]) => new Vector2(x, y)), 64);
}

function Bottle(props: MaterialProps) {
  const [bottle] = useState(createBottle);
  const [cap] = useState(() => cssColor("--graphite"));
  useEffect(() => () => bottle.dispose(), [bottle]);
  return (
    <group>
      <mesh geometry={bottle}><EasedMaterial {...props} clear /></mesh>
      <mesh position={[0, 1.83, 0]}>
        <cylinderGeometry args={[0.34, 0.34, 0.26, 40]} />
        <meshStandardMaterial color={cap} roughness={0.6} />
      </mesh>
    </group>
  );
}

/** Generic spool or resin bottle in the selected variant's colour; no model file is needed. */
export default function MaterialPreview3D({ shape, label, ...material }: MaterialProps & {
  shape: "spool" | "bottle";
  label: string;
}) {
  return (
    <Viewer3DShell label={label} status={
      <p className="absolute left-3 top-3 rounded border border-border bg-surface px-2 py-1 text-xs text-foreground">
        Colour preview, not the exact product
      </p>
    }>
      {shape === "spool" ? <Spool {...material} /> : <Bottle {...material} />}
    </Viewer3DShell>
  );
}
