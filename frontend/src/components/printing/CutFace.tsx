"use client";

import { useEffect, useMemo } from "react";
import { BufferAttribute, BufferGeometry, Color, DoubleSide } from "three";
import type { SamplePart } from "@/lib/three/samplePart";

const WALL = 1.3; // mm

const vertexShader = `

varying vec3 vPart;
void main() {
  vPart = position;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`;

/** The filled face of the opened sample part: solid walls, and the infill between them. */
export function CutFace({ cut, colorHex, infill }: { cut: SamplePart["cut"]; colorHex: string; infill: number }) {
  const geometry = useMemo(() => {
    const points = cut.areas.flatMap(({ x0, x1, z0, z1 }) => [
      x0, cut.y, z0, x1, cut.y, z0, x1, cut.y, z1,
      x0, cut.y, z0, x1, cut.y, z1, x0, cut.y, z1,
    ]);
    const result = new BufferGeometry();
    result.setAttribute("position", new BufferAttribute(new Float32Array(points), 3));
    return result;
  }, [cut]);
  useEffect(() => () => geometry.dispose(), [geometry]);

  // "Inside" means inside any of the areas, so that no wall is drawn where two of them touch.
  const fragmentShader = useMemo(() => {
    const inside = cut.areas
      .map(({ x0, x1, z0, z1 }) => `(x > ${x0.toFixed(3)} && x < ${x1.toFixed(3)} && z > ${z0.toFixed(3)} && z < ${z1.toFixed(3)})`)
      .join(" ||\n    ");
    // Touching areas share an edge exactly; the small overlap keeps that edge inside.
    return `
uniform vec3 uColor;
uniform float uCell;
varying vec3 vPart;
bool solidAt(float x, float z) {
  return ${inside};
}
bool inPart(float x, float z) { return solidAt(x, z) || solidAt(x + 0.01, z) || solidAt(x - 0.01, z); }
void main() {
  float x = vPart.x, z = vPart.z, w = ${WALL.toFixed(2)};
  bool wall = !inPart(x - w, z) || !inPart(x + w, z) || !inPart(x, z - w) || !inPart(x, z + w);
  float fill = 1.0;
  if (!wall && uCell > 0.0) {
    float a = abs(fract((x + z) / uCell) - 0.5) * 2.0;
    float b = abs(fract((x - z) / uCell) - 0.5) * 2.0;
    fill = max(a, b) > 1.0 - 0.88 / uCell ? 0.72 : 0.09;
  }
  gl_FragColor = vec4(uColor * fill, 1.0);
  #include <colorspace_fragment>
}`;
  }, [cut]);
  const uniforms = useMemo(() => ({
    uColor: { value: new Color(colorHex) },
    uCell: { value: infill >= 1 ? 0 : 0.68 / Math.max(infill, 0.05) },
  }), [colorHex, infill]);

  return (
    <mesh geometry={geometry}>
      <shaderMaterial
        key={`${colorHex}${infill}`} side={DoubleSide}
        vertexShader={vertexShader} fragmentShader={fragmentShader} uniforms={uniforms}
      />
    </mesh>
  );
}
