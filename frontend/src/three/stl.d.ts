import type { BufferGeometry } from "three";
import type { TurntableModel } from "./turntable";

export interface Measurements {
  x: number;
  y: number;
  z: number;
  cm3: number;
  triangles: number;
}
export function measure(geometry: BufferGeometry): Measurements;
export function parseStl(buffer: ArrayBuffer): BufferGeometry;
export function sampleFlange(): BufferGeometry;
export function stlModel(geometry: BufferGeometry, colour: string): TurntableModel;
