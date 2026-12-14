import { BufferGeometry, Float32BufferAttribute, LatheGeometry, Vector2 } from "three/src/Three.js";

export const IMPELLER_HEIGHT = 1.62;
const BLADE_TOP = 1.46;
const BLADE_BOTTOM = 0.08;
const BLADES = 18;

const hubRadius = (t: number) => 0.44 + 0.95 * (1 - t) ** 2.4;
const tipRadius = (t: number) => 0.72 + 1.4 * (1 - t) ** 1.15;

/** Radius the nozzle traces at a build height: the widest part of that layer. */
export function layerRadius(y: number): number {
  if (y >= BLADE_TOP) return 0.44;
  return tipRadius(Math.max(0, y) / BLADE_TOP);
}

/** Base disc, curved hub and bore, as one closed solid of revolution. */
export function createHub(segments = 72): LatheGeometry {
  const points: [number, number][] = [
    [0.22, 0], [2.13, 0], [2.16, 0.03], [2.16, 0.09], [2.13, 0.12],
  ];
  for (let i = 0; i <= 20; i += 1) {
    const t = i / 20;
    points.push([hubRadius(t), 0.13 + (BLADE_TOP - 0.13) * t]);
  }
  points.push(
    [0.44, IMPELLER_HEIGHT - 0.02], [0.42, IMPELLER_HEIGHT], [0.24, IMPELLER_HEIGHT],
    [0.22, IMPELLER_HEIGHT - 0.02], [0.22, 0]
  );
  return new LatheGeometry(points.map(([x, y]) => new Vector2(x, y)), segments);
}

/** All blades in one geometry. Each is a closed, twisted sheet, so a cut through it looks solid. */
export function createBlades(rows = 22, columns = 8): BufferGeometry {
  const position: number[] = [];
  const index: number[] = [];
  const ring = columns * 2;
  for (let blade = 0; blade < BLADES; blade += 1) {
    const start = position.length / 3;
    const offset = (blade / BLADES) * Math.PI * 2;
    for (let row = 0; row <= rows; row += 1) {
      const t = row / rows;
      const y = BLADE_BOTTOM + (BLADE_TOP - BLADE_BOTTOM) * t;
      const inner = hubRadius(t) - 0.06;
      const outer = tipRadius(t);
      for (let i = 0; i < ring; i += 1) {
        const front = i < columns;
        const s = (front ? i : ring - 1 - i) / (columns - 1);
        const radius = inner + (outer - inner) * s;
        const thickness = ((front ? -1 : 1) * 0.022) / radius;
        const angle = offset + t * 0.85 - s * 0.5 * (1 - t * 0.4) + thickness;
        position.push(Math.cos(angle) * radius, y, Math.sin(angle) * radius);
      }
    }
    for (let row = 0; row < rows; row += 1) {
      for (let i = 0; i < ring; i += 1) {
        const a = start + row * ring + i;
        const b = start + row * ring + ((i + 1) % ring);
        index.push(a, a + ring, b, b, a + ring, b + ring);
      }
    }
    const top = start + rows * ring;
    for (let i = 0; i < columns - 1; i += 1) {
      const opposite = ring - 1 - i;
      index.push(start + i, start + i + 1, start + opposite);
      index.push(start + i + 1, start + opposite - 1, start + opposite);
      index.push(top + i, top + opposite, top + i + 1);
      index.push(top + i + 1, top + opposite, top + opposite - 1);
    }
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new Float32BufferAttribute(position, 3));
  geometry.setIndex(index);
  geometry.computeVertexNormals();
  return geometry;
}
