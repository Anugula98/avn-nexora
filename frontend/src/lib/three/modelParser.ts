// Reads STL, OBJ and 3MF files into plain triangles. It runs in a Web Worker, so it must not use the
// DOM (three's 3MF loader needs DOMParser) and does not import three.js (a second copy of it would
// be downloaded for the worker).
import { strFromU8, unzipSync } from "three/examples/jsm/libs/fflate.module.js";

export type ParsableFormat = "stl" | "obj" | "3mf";

export interface ParsedModel {
  /** Three vertices per triangle, in mm, Z up, centred on X/Y and standing on Z = 0. */
  positions: Float32Array;
  /** One flat normal per vertex. */
  normals: Float32Array;
  /** 1 for every vertex of a face that would need support. */
  overhang: Uint8Array;
  size: { x: number; y: number; z: number };
}

/** Faces more than this far past vertical usually need support. */
const OVERHANG_LIMIT = -Math.sin(Math.PI / 4);

export function parseModel(buffer: ArrayBuffer, format: ParsableFormat): ParsedModel {
  if (format === "stl") return finishModel(parseStl(buffer));
  if (format === "obj") return finishModel(parseObj(new TextDecoder().decode(buffer)));
  return finishModel(parse3mf(new Uint8Array(buffer)));
}

function parseStl(buffer: ArrayBuffer): Float32Array {
  const view = new DataView(buffer);
  const count = buffer.byteLength >= 84 ? view.getUint32(80, true) : 0;
  // Some binary files start with "solid" too, so the exact length decides first.
  const exact = count > 0 && 84 + count * 50 === buffer.byteLength;
  const startsSolid = /^\s*solid/i.test(new TextDecoder().decode(buffer.slice(0, 80)));
  if (!exact && startsSolid) return parseAsciiStl(new TextDecoder().decode(buffer));
  if (!count || 84 + count * 50 > buffer.byteLength) throw new Error("Not a readable STL file");

  const positions = new Float32Array(count * 9);
  for (let face = 0; face < count; face += 1) {
    const start = 84 + face * 50 + 12; // skip the stored normal: it is often wrong
    for (let i = 0; i < 9; i += 1) positions[face * 9 + i] = view.getFloat32(start + i * 4, true);
  }
  return positions;
}

function parseAsciiStl(text: string): Float32Array {
  const values: number[] = [];
  for (const match of text.matchAll(/vertex\s+(\S+)\s+(\S+)\s+(\S+)/gi)) {
    values.push(Number(match[1]), Number(match[2]), Number(match[3]));
  }
  return new Float32Array(values);
}

function parseObj(text: string): Float32Array {
  const vertices: number[] = [];
  const triangles: number[] = [];
  for (const line of text.split("\n")) {
    const [type, ...parts] = line.trim().split(/\s+/);
    if (type === "v") {
      vertices.push(Number(parts[0]), Number(parts[1]), Number(parts[2]));
    } else if (type === "f") {
      const corners = parts.map((part) => {
        const index = parseInt(part, 10);
        return index < 0 ? vertices.length / 3 + index : index - 1; // negative counts backwards
      });
      for (let i = 1; i < corners.length - 1; i += 1) {
        triangles.push(corners[0], corners[i], corners[i + 1]);
      }
    }
  }
  return expandTriangles(vertices, triangles);
}

function expandTriangles(vertices: ArrayLike<number>, triangles: ArrayLike<number>): Float32Array {
  const positions = new Float32Array(triangles.length * 3);
  for (let i = 0; i < triangles.length; i += 1) {
    for (let axis = 0; axis < 3; axis += 1) {
      positions[i * 3 + axis] = vertices[triangles[i] * 3 + axis]; // undefined becomes NaN
    }
  }
  return positions;
}

const UNIT_MM: Record<string, number> = {
  micron: 0.001, millimeter: 1, centimeter: 10, inch: 25.4, foot: 304.8, meter: 1000,
};
type Matrix = number[]; // the twelve values of a 3MF transform
interface Part { path: string; id: string; matrix: Matrix }
interface MeshObject { mesh: Float32Array | null; parts: Part[] }

const IDENTITY: Matrix = [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0];

function attribute(tag: string, name: string): string | undefined {
  return tag.match(new RegExp(`\\s(?:\\w+:)?${name}\\s*=\\s*["']([^"']*)["']`))?.[1];
}

function readMatrix(tag: string): Matrix {
  const values = attribute(tag, "transform")?.trim().split(/\s+/).map(Number);
  return values?.length === 12 && values.every(Number.isFinite) ? values : IDENTITY;
}

/** Apply `first`, then `second` (3MF multiplies row vectors). */
function combine(first: Matrix, second: Matrix): Matrix {
  const result: Matrix = [];
  for (let row = 0; row < 4; row += 1) {
    for (let column = 0; column < 3; column += 1) {
      let value = row === 3 ? second[9 + column] : 0;
      for (let k = 0; k < 3; k += 1) value += first[row * 3 + k] * second[k * 3 + column];
      result.push(value);
    }
  }
  return result;
}

function readParts(xml: string, tagName: string, ownPath: string): Part[] {
  return [...xml.matchAll(new RegExp(`<(?:\\w+:)?${tagName}\\s[^>]*>`, "g"))].map(([tag]) => ({
    // Slicers keep each object in its own file and point to it with the "path" attribute.
    path: (attribute(tag, "path") ?? ownPath).replace(/^\//, "").toLowerCase(),
    id: attribute(tag, "objectid") ?? "",
    matrix: readMatrix(tag),
  }));
}

function parse3mf(bytes: Uint8Array): Float32Array {
  const files = unzipSync(bytes, { filter: (file) => /\.(model|rels)$/i.test(file.name) });
  const models = Object.keys(files).filter((name) => /\.model$/i.test(name));
  const relations = files["_rels/.rels"] ? strFromU8(files["_rels/.rels"]) : "";
  const rootTag = relations.match(/<Relationship\s[^>]*3dmodel"[^>]*>/i)?.[0] ?? "";
  const root = attribute(rootTag, "Target")?.replace(/^\//, "").toLowerCase() ?? "3d/3dmodel.model";

  const objects = new Map<string, MeshObject>();
  let items: Part[] = [];
  let scale = 1;
  for (const name of models) {
    const path = name.toLowerCase();
    const xml = strFromU8(files[name]);
    for (const [block, openTag] of xml.matchAll(/(<(?:\w+:)?object\s[^>]*>)[\s\S]*?<\/(?:\w+:)?object>/g)) {
      const vertices: number[] = [];
      for (const [tag] of block.matchAll(/<(?:\w+:)?vertex\s[^>]*>/g)) {
        vertices.push(Number(attribute(tag, "x")), Number(attribute(tag, "y")), Number(attribute(tag, "z")));
      }
      const triangles: number[] = [];
      for (const [tag] of block.matchAll(/<(?:\w+:)?triangle\s[^>]*>/g)) {
        triangles.push(Number(attribute(tag, "v1")), Number(attribute(tag, "v2")), Number(attribute(tag, "v3")));
      }
      objects.set(`${path}#${attribute(openTag, "id")}`, {
        mesh: triangles.length ? expandTriangles(vertices, triangles) : null,
        parts: readParts(block, "component", path),
      });
    }
    if (path === root || models.length === 1) {
      items = readParts(xml.match(/<(?:\w+:)?build[\s>][\s\S]*?<\/(?:\w+:)?build>/)?.[0] ?? "", "item", path);
      scale = UNIT_MM[attribute(xml.match(/<(?:\w+:)?model\s[^>]*>/)?.[0] ?? "", "unit") ?? "millimeter"] ?? 1;
    }
  }

  const meshes: Float32Array[] = [];
  const place = (part: Part, outer: Matrix, depth: number) => {
    const object = objects.get(`${part.path}#${part.id}`);
    if (!object || depth > 16) return; // a missing reference, or objects that contain themselves
    const matrix = combine(part.matrix, outer);
    if (object.mesh) {
      const moved = new Float32Array(object.mesh.length);
      for (let i = 0; i < moved.length; i += 3) {
        for (let axis = 0; axis < 3; axis += 1) {
          moved[i + axis] = scale * (
            object.mesh[i] * matrix[axis] + object.mesh[i + 1] * matrix[3 + axis] +
            object.mesh[i + 2] * matrix[6 + axis] + matrix[9 + axis]
          );
        }
      }
      meshes.push(moved);
    }
    object.parts.forEach((child) => place(child, matrix, depth + 1));
  };
  items.forEach((item) => place(item, IDENTITY, 0));

  const positions = new Float32Array(meshes.reduce((total, mesh) => total + mesh.length, 0));
  let offset = 0;
  for (const mesh of meshes) {
    positions.set(mesh, offset);
    offset += mesh.length;
  }
  return positions;
}

/** Centre the triangles on the bed and work out normals, size and overhanging faces. */
export function finishModel(positions: Float32Array): ParsedModel {
  if (positions.length < 9 || positions.length % 9 !== 0) throw new Error("Model contains no geometry");
  const low = [Infinity, Infinity, Infinity];
  const high = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < positions.length; i += 1) {
    const value = positions[i];
    if (!Number.isFinite(value)) throw new Error("Model contains invalid coordinates");
    if (value < low[i % 3]) low[i % 3] = value;
    if (value > high[i % 3]) high[i % 3] = value;
  }
  const move = [(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]];
  for (let i = 0; i < positions.length; i += 1) positions[i] -= move[i % 3];

  const size = { x: high[0] - low[0], y: high[1] - low[1], z: high[2] - low[2] };
  const onBed = Math.max(size.z * 0.002, 0.01);
  const normals = new Float32Array(positions.length);
  const overhang = new Uint8Array(positions.length / 3);
  for (let i = 0; i < positions.length; i += 9) {
    const [ax, ay, az, bx, by, bz, cx, cy, cz] = positions.subarray(i, i + 9);
    const [ux, uy, uz, vx, vy, vz] = [bx - ax, by - ay, bz - az, cx - ax, cy - ay, cz - az];
    const [nx, ny, nz] = [uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx];
    const length = Math.hypot(nx, ny, nz) || 1;
    for (let k = 0; k < 9; k += 3) normals.set([nx / length, ny / length, nz / length], i + k);
    if (nz / length < OVERHANG_LIMIT && Math.max(az, bz, cz) > onBed) overhang.fill(1, i / 3, i / 3 + 3);
  }
  return { positions, normals, overhang, size };
}
