import * as THREE from 'three';
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js';
import { mergeGeometries, toCreasedNormals } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { filament } from './studio.js';

// STL files are unitless; slicers read them as millimetres, and so does this.
export function measure(geometry) {
  geometry.computeBoundingBox();
  const size = geometry.boundingBox.getSize(new THREE.Vector3());
  const p = geometry.attributes.position, a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  let volume = 0;
  for (let i = 0; i < p.count; i += 3) {
    a.fromBufferAttribute(p, i); b.fromBufferAttribute(p, i + 1); c.fromBufferAttribute(p, i + 2);
    volume += a.dot(b.cross(c)) / 6;
  }
  return { x: size.x, y: size.y, z: size.z, cm3: Math.abs(volume) / 1000, triangles: p.count / 3 };
}

export function parseStl(buffer) {
  const g = new STLLoader().parse(buffer);
  if (!g.attributes.position?.count) throw new Error('empty');
  return g;
}

// A flanged bushing, 80 mm across.
export function sampleFlange() {
  const hole = (shape, x, y, r) => shape.holes.push(new THREE.Path().absarc(x, y, r, 0, Math.PI * 2, true));
  const plate = new THREE.Shape();
  for (let i = 0; i < 180; i++) {
    const a = (i / 180) * Math.PI * 2, r = 33 + 7 * Math.cos(5 * a);
    plate[i ? 'lineTo' : 'moveTo'](r * Math.cos(a), r * Math.sin(a));
  }
  hole(plate, 0, 0, 11);
  for (let i = 0; i < 5; i++) { const a = (i / 5) * Math.PI * 2; hole(plate, 31 * Math.cos(a), 31 * Math.sin(a), 3.2); }
  const hub = new THREE.Shape();
  for (let i = 0; i < 96; i++) { const a = (i / 96) * Math.PI * 2; hub[i ? 'lineTo' : 'moveTo'](18 * Math.cos(a), 18 * Math.sin(a)); }
  hole(hub, 0, 0, 11);
  const solid = (shape, depth, z) => {
    const g = new THREE.ExtrudeGeometry(shape, { depth: depth - 2, bevelEnabled: true, bevelSize: 0.8, bevelThickness: 1, bevelOffset: -0.8, bevelSegments: 3, curveSegments: 48 });
    g.translate(0, 0, z + 1);
    return g;
  };
  return mergeGeometries([solid(plate, 8, 0), solid(hub, 28, 8)]); // STL convention: Z is up
}

export function stlModel(geometry, color) {
  let g = geometry.clone();
  g.rotateX(-Math.PI / 2);
  // smooth curves, crisp edges; skipped for very dense scans, where it is slow
  if (g.attributes.position.count < 600000) g = toCreasedNormals(g, 0.6); else g.computeVertexNormals();
  const material = filament(color, 'satin');
  const mesh = new THREE.Mesh(g, material);
  mesh.castShadow = mesh.receiveShadow = true;
  const group = new THREE.Group(); group.add(mesh);
  return { group, setColor: (c) => material.color.set(c) };
}
