import type { ParsedModel } from "./modelParser";

/** A solid area of the cut face: x and z, in mm, on the plane that cuts the part. */
export interface CutArea { x0: number; x1: number; z0: number; z1: number }

export interface SamplePart {
  model: ParsedModel;
  volumeCm3: number;
  triangles: number;
  cut: { y: number; areas: CutArea[] };
}

const UNIT = 1 / 50; // the file holds whole numbers of 0.02 mm

// The flange in its own coordinates, cut along y = 0: walls of the tube, and the plate with a hole.
const CUT_AREAS: CutArea[] = [
  { x0: 11, x1: 18, z0: 0, z1: 36 },
  { x0: 18, x1: 27, z0: 0, z1: 8 },
  { x0: 33, x1: 37.49, z0: 0, z1: 8 },
  { x0: -18, x1: -11, z0: 0, z1: 36 },
  { x0: -21, x1: -18, z0: 0, z1: 8 },
];

function bytes(text: string): ArrayBuffer {
  const raw = atob(text);
  const result = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i += 1) result[i] = raw.charCodeAt(i);
  return result.buffer;
}

/** Our own part, for customers who have no file at hand. It is never uploaded. */
export async function loadSamplePart(): Promise<SamplePart> {
  const [{ finishModel }, file] = await Promise.all([import("./modelParser"), import("./samplePart.json")]);
  const vertices = new Int16Array(bytes(file.vertices));
  const corners = new Uint16Array(bytes(file.triangles));
  const positions = new Float32Array(corners.length * 3);
  let low = [Infinity, Infinity];
  let high = [-Infinity, -Infinity];
  corners.forEach((corner, index) => {
    const point = [0, 1, 2].map((axis) => vertices[corner * 3 + axis] * UNIT);
    positions.set(point, index * 3);
    low = low.map((value, axis) => Math.min(value, point[axis]));
    high = high.map((value, axis) => Math.max(value, point[axis]));
  });
  let volume = 0;
  for (let i = 0; i < positions.length; i += 9) {
    const [ax, ay, az, bx, by, bz, cx, cy, cz] = positions.subarray(i, i + 9);
    volume += (ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)) / 6;
  }
  // finishModel moves the part to the middle of the bed; the cut moves with it.
  const [moveX, moveY] = [0, 1].map((axis) => (low[axis] + high[axis]) / 2);
  return {
    model: finishModel(positions),
    volumeCm3: Math.abs(volume) / 1000,
    triangles: corners.length / 3,
    cut: { y: -moveY, areas: CUT_AREAS.map((area) => ({ ...area, x0: area.x0 - moveX, x1: area.x1 - moveX })) },
  };
}
