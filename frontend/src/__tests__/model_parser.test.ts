import { describe, expect, it } from "vitest";
import { strToU8, zipSync } from "three/examples/jsm/libs/fflate.module.js";
import { parseModel } from "@/lib/three/modelParser";

const text = (value: string) => new TextEncoder().encode(value).buffer as ArrayBuffer;

function binaryStl(triangles: number[][], header = ""): ArrayBuffer {
  const buffer = new ArrayBuffer(84 + triangles.length * 50);
  new Uint8Array(buffer).set(new TextEncoder().encode(header));
  const view = new DataView(buffer);
  view.setUint32(80, triangles.length, true);
  triangles.forEach((values, face) =>
    values.forEach((value, i) => view.setFloat32(84 + face * 50 + 12 + i * 4, value, true))
  );
  return buffer;
}

const MESH = `<mesh><vertices><vertex x="0" y="0" z="0"/><vertex x="10" y="0" z="0"/>
  <vertex x="0" y="10" z="0"/><vertex x="0" y="0" z="10"/></vertices>
  <triangles><triangle v1="0" v2="2" v3="1"/><triangle v1="0" v2="1" v3="3"/></triangles></mesh>`;
const RELS = `<Relationships><Relationship Target="/3D/3dmodel.model" Id="r" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>`;
function zip(files: Record<string, string>): ArrayBuffer {
  const packed = zipSync(Object.fromEntries(Object.entries(files).map(([name, xml]) => [name, strToU8(xml)])));
  return packed.buffer.slice(packed.byteOffset, packed.byteOffset + packed.byteLength) as ArrayBuffer;
}

describe("model parser", () => {
  it("reads binary STL, even with a 'solid' header, and stands it on the bed", () => {
    const { positions, size } = parseModel(binaryStl([[10, 10, 5, 30, 10, 5, 10, 50, 25]], "solid part"), "stl");
    expect(size).toEqual({ x: 20, y: 40, z: 20 });
    expect([...positions]).toEqual([-10, -20, 0, 10, -20, 0, -10, 20, 20]);
  });

  it("reads ASCII STL", () => {
    const stl = `solid a\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1e1 0 0\nvertex 0 10 2\nendloop\nendfacet\nendsolid`;
    expect(parseModel(text(stl), "stl").size).toEqual({ x: 10, y: 10, z: 2 });
  });

  it("reads OBJ polygons and backward references", () => {
    const { positions } = parseModel(text("v 0 0 0\nv 4 0 0\nv 4 4 0\nv 0 4 1\nf 1/1/1 2 3 -1\n"), "obj");
    expect(positions.length).toBe(2 * 9);
  });

  it("applies 3MF units, transforms and objects kept in separate files", () => {
    const scaled = zip({
      "_rels/.rels": RELS,
      "3D/3dmodel.model": `<model unit="centimeter"><resources><object id="2"><components>
        <component p:path="/3D/Objects/part.model" objectid="1" transform="2 0 0 0 1 0 0 0 1 0 0 0"/>
        </components></object></resources><build><item objectid="2" transform="1 0 0 0 1 0 0 0 3 5 5 5"/></build></model>`,
      "3D/Objects/part.model": `<model unit="centimeter"><resources><object id="1">${MESH}</object></resources><build/></model>`,
    });
    expect(parseModel(scaled, "3mf").size).toEqual({ x: 200, y: 100, z: 300 });
  });

  it("stops on a 3MF object that contains itself", () => {
    const loop = zip({
      "3D/3dmodel.model": `<model><resources><object id="1">${MESH}</object><object id="2"><components><component objectid="2"/><component objectid="1"/></components></object></resources><build><item objectid="2"/></build></model>`,
    });
    expect(parseModel(loop, "3mf").size.x).toBe(10);
  });

  it("marks steep undersides, but not the face on the bed", () => {
    const down = (z: number) => [0, 0, z, 0, 10, z, 10, 0, z];
    const { overhang } = parseModel(binaryStl([down(0), down(20), [0, 0, 20, 10, 0, 20, 0, 10, 20]]), "stl");
    expect([...overhang]).toEqual([0, 0, 0, 1, 1, 1, 0, 0, 0]);
  });

  it.each([
    ["too short", new ArrayBuffer(3), "stl"],
    ["cut off", binaryStl([[0, 0, 0, 1, 0, 0, 0, 1, 0]]).slice(0, 100), "stl"],
    ["without faces", text("v 0 0 0"), "obj"],
    ["with a missing vertex", text("v 0 0 0\nf 1 2 3"), "obj"],
    ["not a zip", text("hello"), "3mf"],
  ] as const)("rejects a file that is %s", (_label, buffer, format) => {
    expect(() => parseModel(buffer, format)).toThrow();
  });
});
