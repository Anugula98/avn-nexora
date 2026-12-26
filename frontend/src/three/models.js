// Every product model, built from geometry. 1 unit = 100 mm.
// Each builder returns { group, setColor? }.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { canvasTexture, filament, mat } from './studio.js';

const TAU = Math.PI * 2;

function mesh(geometry, material, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(geometry, material);
  m.position.set(x, y, z);
  m.castShadow = m.receiveShadow = true;
  return m;
}
const rbox = (w, h, d, r = 0.04) => new RoundedBoxGeometry(w, h, d, 4, r);
const cyl = (r, h, seg = 48, r2 = r) => new THREE.CylinderGeometry(r, r2, h, seg);

/* ---------- printed parts ---------- */

// A part is one closed outline per height, which is also the nozzle's path.
export const PARTS = {
  vase: {
    height: 1.7,
    outer: (a, t) => {
      const body = 0.4 + 0.27 * Math.sin(Math.PI * (0.12 + t * 0.98)) + 0.1 * t * t;
      return body * (1 + 0.085 * Math.cos(9 * (a + t * 1.15)));
    },
    inner: (a, t, o) => o - 0.035,
  },
  gear: {
    height: 0.6,
    outer: (a, t) => {
      const twist = Math.abs(t - 0.5) * 0.34;
      return 0.74 + 0.085 * THREE.MathUtils.clamp(2.1 * Math.cos(18 * (a + twist)), -1, 1);
    },
    inner: () => 0.24,
  },
  lamp: {
    height: 1.35,
    outer: (a, t) => (0.62 - 0.22 * t) * (1 + 0.07 * Math.cos(6 * a + 5 * Math.sin(t * Math.PI))),
    inner: (a, t, o) => o - 0.03,
  },
};

// Real layers: each one is its own bead, and triangles are stored in print order,
// so drawing the first N of them shows the part exactly as far as it is printed.
export function printedPart({ part = 'vase', layers = 110, segments = 168, color = '#35b8d8', finish = 'satin' } = {}) {
  const def = PARTS[part] || PARTS.vase;
  const lh = def.height / layers;
  const P = 5;
  const ring = segments + 1;
  const pos = new Float32Array(layers * ring * P * 3);
  const index = new Uint32Array(layers * segments * (P - 1) * 6);
  let v = 0, n = 0;
  for (let l = 0; l < layers; l++) {
    const t = l / (layers - 1);
    const y0 = l * lh, y1 = y0 + lh;
    for (let s = 0; s < ring; s++) {
      const a = (s / segments) * TAU;
      const o = def.outer(a, t), i = def.inner(a, t, o);
      const c = Math.cos(a), d = Math.sin(a);
      for (const [r, y] of [[o, y0], [o + lh * 0.42, (y0 + y1) / 2], [o, y1], [i, y1], [i, y0]]) {
        pos[v++] = r * c; pos[v++] = y; pos[v++] = r * d;
      }
    }
    for (let s = 0; s < segments; s++) {
      const a = (l * ring + s) * P, b = a + P;
      for (let p = 0; p < P - 1; p++) {
        index[n++] = a + p; index[n++] = a + p + 1; index[n++] = b + p;
        index[n++] = b + p; index[n++] = a + p + 1; index[n++] = b + p + 1;
      }
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setIndex(new THREE.BufferAttribute(index, 1));
  g.computeVertexNormals();
  const material = filament(color, finish);
  const group = new THREE.Group();
  group.add(mesh(g, material));
  const perSegment = (P - 1) * 6;
  return {
    group, layers, layerHeight: lh,
    setColor: (c) => material.color.set(c),
    // progress in layers: 12.5 = twelve layers and half of the thirteenth
    setProgress(p) {
      g.setDrawRange(0, Math.floor(THREE.MathUtils.clamp(p, 0, layers) * segments) * perSegment);
    },
    nozzleAt(p) {
      const l = Math.min(Math.floor(p), layers - 1);
      const a = (p - Math.floor(p)) * TAU;
      const r = def.outer(a, l / (layers - 1)) - 0.015;
      return { x: r * Math.cos(a), y: (l + 1) * lh, z: r * Math.sin(a) };
    },
  };
}

/* ---------- spool ---------- */

function labelTexture(text) {
  return canvasTexture(512, 512, (g) => {
    g.fillStyle = '#f3f6f8'; g.fillRect(0, 0, 512, 512);
    g.translate(256, 256);
    g.textAlign = 'center'; g.textBaseline = 'middle';
    // text along the top of the ring, or along the bottom, both the right way up
    const arc = (str, radius, font, fill, dir) => {
      g.font = font; g.fillStyle = fill;
      const widths = [...str].map((c) => g.measureText(c).width + 2);
      let a = (-dir * widths.reduce((p, c) => p + c, 0)) / radius / 2;
      [...str].forEach((c, i) => {
        a += (dir * widths[i]) / radius / 2;
        g.save(); g.rotate(a); g.translate(0, -dir * radius); g.fillText(c, 0, 0); g.restore();
        a += (dir * widths[i]) / radius / 2;
      });
    };
    arc('AVN Nexora', 205, '700 52px "Space Grotesk Variable", sans-serif', '#111b24', 1);
    arc(text, 205, '600 40px "Inter Variable", sans-serif', '#0c7d99', -1);
  }, { srgb: true });
}

export function spool({ color = '#35b8d8', finish = 'satin', label = 'PLA+ 1.75 mm' } = {}) {
  const group = new THREE.Group();
  const black = mat.black();
  const shape = new THREE.Shape().absarc(0, 0, 1, 0, TAU);
  shape.holes.push(new THREE.Path().absarc(0, 0, 0.27, 0, TAU, true));
  for (let i = 0; i < 8; i++) {
    const a = ((i + 0.5) / 8) * TAU;
    shape.holes.push(new THREE.Path().absarc(Math.cos(a) * 0.73, Math.sin(a) * 0.73, 0.125, 0, TAU, true));
  }
  const flange = new THREE.ExtrudeGeometry(shape, { depth: 0.03, bevelEnabled: true, bevelSize: 0.012, bevelThickness: 0.012, bevelSegments: 3, curveSegments: 72 });
  group.add(mesh(flange, black, 0, 0, 0.3), mesh(flange, black, 0, 0, -0.33));

  const hub = mesh(new THREE.CylinderGeometry(0.28, 0.28, 0.62, 64, 1, true), new THREE.MeshStandardMaterial({ color: 0x14181c, roughness: 0.5, side: THREE.DoubleSide }));
  hub.rotation.x = Math.PI / 2;
  group.add(hub);

  // Wound filament: one half-round bump per wrap.
  const wraps = 30, w = 0.6, pts = [new THREE.Vector2(0.45, -w / 2)];
  for (let i = 0; i < wraps; i++) for (let k = 0; k < 6; k++) {
    const u = k / 6;
    pts.push(new THREE.Vector2(0.885 + 0.011 * Math.sin(u * Math.PI), -w / 2 + ((i + u) * w) / wraps));
  }
  pts.push(new THREE.Vector2(0.45, w / 2));
  const material = filament(color, finish);
  const wound = mesh(new THREE.LatheGeometry(pts, 96), material);
  wound.rotation.x = Math.PI / 2;
  group.add(wound);

  const sticker = mesh(new THREE.RingGeometry(0.3, 0.55, 72), new THREE.MeshStandardMaterial({ map: labelTexture(label), roughness: 0.5 }), 0, 0, 0.344);
  sticker.castShadow = false;
  group.add(sticker);
  return { group, setColor: (c) => material.color.set(c) };
}

/* ---------- printer ---------- */

function extrusion(length, material) {
  const s = 0.1, slot = 0.032, deep = 0.045;
  const p = new THREE.Shape();
  const side = [[-s, -s], [-slot, -s], [-slot, -s + deep], [slot, -s + deep], [slot, -s]];
  let first = true;
  for (let q = 0; q < 4; q++) {
    const c = Math.round(Math.cos((q * Math.PI) / 2)), d = Math.round(Math.sin((q * Math.PI) / 2));
    for (const [x, y] of side) {
      const X = x * c - y * d, Y = x * d + y * c;
      first ? p.moveTo(X, Y) : p.lineTo(X, Y);
      first = false;
    }
  }
  const g = new THREE.ExtrudeGeometry(p, { depth: length, bevelEnabled: true, bevelSize: 0.006, bevelThickness: 0.004, bevelSegments: 2 });
  g.translate(0, 0, -length / 2);
  return mesh(g, material);
}

function fan(radius, shellMat) {
  const g = new THREE.Group();
  const hubR = radius * 0.36;
  const blades = new THREE.Group();
  const bladeMat = new THREE.MeshPhysicalMaterial({ color: 0x1b2025, roughness: 0.35, clearcoat: 0.4, side: THREE.DoubleSide });
  for (let i = 0; i < 9; i++) {
    const b = mesh(new THREE.PlaneGeometry(radius * 0.6, radius * 0.42, 4, 1), bladeMat);
    b.position.x = radius * 0.64; b.rotation.x = 0.65;
    const arm = new THREE.Group(); arm.rotation.z = (i / 9) * TAU; arm.add(b); blades.add(arm);
  }
  const hub = mesh(cyl(hubR, 0.04, 32), bladeMat); hub.rotation.x = Math.PI / 2; hub.position.z = 0.015;
  blades.add(hub);
  const ring = mesh(new THREE.TorusGeometry(radius * 1.04, radius * 0.09, 12, 48), shellMat);
  const back = mesh(new THREE.CircleGeometry(radius, 40), new THREE.MeshStandardMaterial({ color: 0x06080a, roughness: 0.9 }), 0, 0, -0.035);
  g.add(back, blades, ring);
  g.userData.blades = blades;
  return g;
}

function nozzle() {
  const g = new THREE.Group(), brass = mat.brass();
  g.add(mesh(new THREE.CylinderGeometry(0.062, 0.012, 0.075, 32), brass, 0, 0.0375, 0));
  g.add(mesh(cyl(0.078, 0.06, 6), brass, 0, 0.105, 0));
  return g;
}

function toolhead() {
  const g = new THREE.Group();
  const shell = mat.shell(), black = mat.black();
  g.add(nozzle());
  g.add(mesh(rbox(0.26, 0.15, 0.22, 0.03), mat.rubber(), 0, 0.21, 0));
  g.add(mesh(rbox(0.62, 0.78, 0.46, 0.09), shell, 0, 0.72, 0.02));
  g.add(mesh(rbox(0.48, 0.5, 0.05, 0.02), black, 0, 0.74, 0.245));
  const f = fan(0.185, mat.aluminium()); f.position.set(0, 0.74, 0.285); g.add(f);
  // part-cooling ducts
  for (const x of [-0.24, 0.24]) {
    const duct = mesh(rbox(0.1, 0.3, 0.2, 0.03), black, x, 0.24, 0.02);
    duct.rotation.z = x > 0 ? -0.35 : 0.35; g.add(duct);
  }
  g.add(mesh(cyl(0.05, 0.12, 24), mat.steel(), 0, 1.16, 0));
  const led = mesh(rbox(0.2, 0.02, 0.03, 0.008), new THREE.MeshBasicMaterial({ color: 0xf4fbff }), 0, 0.33, 0.2);
  led.castShadow = false; g.add(led);
  g.userData.blades = f.userData.blades;
  return g;
}

export function printer({ color = '#35b8d8', finish = 'satin', part = 'vase', layerHeight = 0.0155, layers = Math.round((PARTS[part] || PARTS.vase).height / layerHeight), segments = 168, progress = 0.7 } = {}) {
  const group = new THREE.Group();
  const alu = mat.aluminium(), powder = mat.powder(), black = mat.black(), steel = mat.steel(), rubber = mat.rubber();
  const BED_Y = 0.78;

  // base and frame
  group.add(mesh(rbox(3.7, 0.34, 1.1, 0.07), powder, 0, 0.25, 0));
  for (const x of [-0.62, 0.62]) {
    const rail = extrusion(3.5, alu); rail.position.set(x, 0.5, 0); group.add(rail);
    for (const z of [-1.78, 1.78]) group.add(mesh(rbox(0.24, 0.24, 0.05, 0.02), black, x, 0.5, z));
    for (const z of [-1.5, 1.5]) group.add(mesh(cyl(0.11, 0.38, 32), rubber, x, 0.2, z));
  }
  for (const x of [-1.5, 1.5]) for (const z of [-0.35, 0.35]) group.add(mesh(cyl(0.12, 0.1, 32), rubber, x, 0.05, z));
  const screwTex = canvasTexture(8, 64, (g) => {
    g.fillStyle = '#fff'; g.fillRect(0, 0, 8, 64); g.fillStyle = '#000'; g.fillRect(0, 0, 8, 26);
  }, { repeat: [1, 42] });
  const screwMat = new THREE.MeshStandardMaterial({ color: 0xc9ced2, metalness: 1, roughness: 0.3, bumpMap: screwTex, bumpScale: 3 });
  for (const x of [-1.72, 1.72]) {
    const post = extrusion(3.7, alu); post.rotation.x = Math.PI / 2; post.position.set(x, 2.25, -0.35); group.add(post);
    group.add(mesh(rbox(0.3, 0.3, 0.34, 0.05), black, x, 0.55, -0.35));
    group.add(mesh(cyl(0.035, 3.4, 20), screwMat, x * 0.9, 2.2, -0.35));
    group.add(mesh(rbox(0.26, 0.28, 0.26, 0.03), black, x * 0.9, 0.56, -0.35));
  }
  const top = extrusion(3.64, alu); top.rotation.y = Math.PI / 2; top.position.set(0, 4.1, -0.35); group.add(top);
  for (const x of [-1.78, 1.78]) group.add(mesh(rbox(0.16, 0.26, 0.26, 0.04), black, x, 4.1, -0.35));

  // touchscreen
  const screenCanvas = document.createElement('canvas'); screenCanvas.width = 512; screenCanvas.height = 288;
  const screenTex = new THREE.CanvasTexture(screenCanvas); screenTex.colorSpace = THREE.SRGBColorSpace;
  const screen = new THREE.Group(); screen.position.set(2.0, 0.62, 0.78); screen.rotation.x = -0.5;
  screen.add(mesh(rbox(0.94, 0.58, 0.07, 0.03), black));
  const face = mesh(new THREE.PlaneGeometry(0.84, 0.4725), new THREE.MeshBasicMaterial({ map: screenTex }), 0, 0, 0.0365);
  face.castShadow = false; screen.add(face); group.add(screen);

  // bed, moves front to back
  const bed = new THREE.Group(); group.add(bed);
  bed.add(mesh(rbox(1.5, 0.06, 1.9, 0.02), powder, 0, BED_Y - 0.14, 0));
  bed.add(mesh(rbox(2.5, 0.06, 2.5, 0.025), black, 0, BED_Y - 0.055, 0));
  bed.add(mesh(rbox(2.46, 0.022, 2.46, 0.01), mat.pei(), 0, BED_Y - 0.011, 0));
  for (const x of [-1.05, 1.05]) for (const z of [-1.05, 1.05]) bed.add(mesh(cyl(0.085, 0.07, 18), rubber, x, BED_Y - 0.125, z));
  const printed = printedPart({ part, layers, segments, color, finish });
  printed.group.position.y = BED_Y; bed.add(printed.group);

  // gantry, moves up
  const gantry = new THREE.Group(); group.add(gantry);
  const beam = extrusion(3.5, alu); beam.rotation.y = Math.PI / 2; beam.position.set(0, 0.74, -0.35); gantry.add(beam);
  for (const x of [-1.64, 1.64]) {
    gantry.add(mesh(rbox(0.34, 0.5, 0.3, 0.05), black, x, 0.74, -0.2));
    const wheel = mesh(cyl(0.075, 0.1, 28), steel, x, 0.74, -0.02); wheel.rotation.x = Math.PI / 2; gantry.add(wheel);
  }
  const motor = mesh(rbox(0.34, 0.34, 0.34, 0.03), powder, -1.64, 1.13, -0.25); gantry.add(motor);
  for (const y of [0.685, 0.795]) gantry.add(mesh(new THREE.BoxGeometry(3.2, 0.012, 0.05), rubber, 0, y, -0.2));
  const head = toolhead(); gantry.add(head);

  // filament spool on a stand beside the printer, with a guide tube to the toolhead
  const reel = spool({ color, finish });
  reel.group.rotation.y = -0.42; reel.group.position.set(2.75, 1.13, -0.75); group.add(reel.group);
  const stand = new THREE.Group(); stand.position.copy(reel.group.position); stand.rotation.y = -0.42; group.add(stand);
  const axle = mesh(cyl(0.2, 0.86, 32), steel); axle.rotation.x = Math.PI / 2; stand.add(axle);
  for (const z of [-0.46, 0.46]) {
    stand.add(mesh(rbox(0.14, 1.1, 0.06, 0.02), powder, 0, -0.5, z));
    stand.add(mesh(rbox(0.9, 0.08, 0.1, 0.03), powder, 0, -1.07, z));
  }
  const tube = new THREE.Mesh(new THREE.BufferGeometry(), mat.ptfe()); tube.castShadow = true; group.add(tube);
  function routeTube(x, y) {
    tube.geometry.dispose();
    tube.geometry = new THREE.TubeGeometry(new THREE.CatmullRomCurve3([
      new THREE.Vector3(x, y + 1.2, 0), new THREE.Vector3(x + 0.04, y + 1.55, -0.02),
      new THREE.Vector3((x + 2.4) / 2 + 0.2, Math.max(y + 1.95, 3.2), -0.45),
      new THREE.Vector3(2.62, 2.75, -0.75), new THREE.Vector3(2.72, 2.02, -0.75),
    ]), 40, 0.026, 8);
  }

  let drawn = '';
  function drawScreen(p) {
    const layer = Math.max(1, Math.min(printed.layers, Math.ceil(p))), done = p >= printed.layers;
    const key = `${layer}${done}`;
    if (key === drawn) return;
    drawn = key;
    const g = screenCanvas.getContext('2d');
    g.fillStyle = '#0c151d'; g.fillRect(0, 0, 512, 288);
    g.fillStyle = '#eaf4f8'; g.font = '600 40px "Space Grotesk Variable", sans-serif'; g.fillText(done ? 'Finished' : 'Printing', 34, 66);
    g.font = '700 92px "Space Grotesk Variable", sans-serif'; g.fillText(`${Math.round((p / printed.layers) * 100)}%`, 30, 172);
    g.fillStyle = '#8fa6b4'; g.font = '500 30px "Inter Variable", sans-serif'; g.fillText(`Layer ${layer}/${printed.layers}`, 290, 168);
    g.fillStyle = '#243643'; g.fillRect(34, 214, 444, 20);
    g.fillStyle = '#4cc9e8'; g.fillRect(34, 214, (444 * p) / printed.layers, 20);
    screenTex.needsUpdate = true;
  }

  const api = {
    group, layers: printed.layers, blades: head.userData.blades, head, gantry,
    setColor(c) { printed.setColor(c); reel.setColor(c); },
    // x: how strongly the head follows the outline (0 parks it in the middle)
    setProgress(p) {
      printed.setProgress(p);
      const done = p >= printed.layers;
      const n = printed.nozzleAt(done ? printed.layers - 0.001 : p);
      const lift = done ? 0.45 : 0;
      gantry.position.y = BED_Y + n.y + lift;
      head.position.x = done ? -1.1 : n.x;
      bed.position.z = done ? 0.55 : -n.z;
      reel.group.rotation.z = -p * 0.05;
      routeTube(head.position.x, gantry.position.y);
      drawScreen(p);
    },
  };
  api.setProgress(progress * printed.layers);
  return api;
}

/* ---------- other categories ---------- */

function scanner() {
  const group = new THREE.Group();
  const shell = mat.shell(), black = mat.black(), glass = mat.glass(), alu = mat.aluminium();
  group.add(mesh(rbox(2.1, 0.66, 0.42, 0.18), shell, 0, 1.45, 0));
  group.add(mesh(rbox(1.92, 0.5, 0.06, 0.028), black, 0, 1.45, 0.2));
  for (const x of [-0.66, 0.66]) {
    const ring = mesh(cyl(0.2, 0.12, 48), alu, x, 1.45, 0.25); ring.rotation.x = Math.PI / 2;
    const lens = mesh(new THREE.SphereGeometry(0.2, 40, 20, 0, TAU, 0, 0.95), glass, x, 1.45, 0.185); lens.rotation.x = Math.PI / 2;
    group.add(ring, lens);
  }
  const projector = mesh(cyl(0.11, 0.1, 40), glass, 0, 1.45, 0.25); projector.rotation.x = Math.PI / 2; group.add(projector);
  const glow = mesh(new THREE.TorusGeometry(0.15, 0.014, 10, 48), new THREE.MeshBasicMaterial({ color: 0x74e0ff }), 0, 1.45, 0.24); group.add(glow);
  const grip = mesh(rbox(0.4, 1.12, 0.36, 0.14), black, 0, 0.66, -0.03); grip.rotation.x = 0.08; group.add(grip);
  group.add(mesh(rbox(0.13, 0.17, 0.05, 0.02), alu, 0, 0.98, 0.16));
  group.add(mesh(cyl(0.44, 0.07, 56, 0.48), mat.powder(), 0, 0.04, 0));
  return { group };
}

function bottleLabel() {
  return canvasTexture(1024, 420, (g) => {
    g.fillStyle = '#f4f7f9'; g.fillRect(0, 0, 1024, 420);
    g.fillStyle = '#12a5c9'; g.fillRect(0, 320, 1024, 100);
    g.textAlign = 'center';
    for (const x of [256, 768]) {
      g.fillStyle = '#111b24'; g.font = '700 70px "Space Grotesk Variable", sans-serif'; g.fillText('AVN Nexora', x, 130);
      g.font = '600 50px "Inter Variable", sans-serif'; g.fillText('Photopolymer resin', x, 225);
      g.fillStyle = '#fff'; g.font = '600 50px "Inter Variable", sans-serif'; g.fillText('405 nm', x, 388);
    }
  }, { srgb: true });
}
function resin() {
  const group = new THREE.Group();
  const v = (x, y) => new THREE.Vector2(x, y);
  const bottle = mesh(new THREE.LatheGeometry([v(0, 0), v(0.46, 0), v(0.51, 0.02), v(0.53, 0.07), v(0.53, 1.36), v(0.52, 1.46), v(0.46, 1.56), v(0.32, 1.66), v(0.24, 1.71), v(0.23, 1.78), v(0.23, 1.84)], 72), mat.black());
  const label = mesh(new THREE.CylinderGeometry(0.534, 0.534, 0.88, 72, 1, true), new THREE.MeshStandardMaterial({ map: bottleLabel(), roughness: 0.45 }), 0, 0.72, 0);
  label.rotation.y = Math.PI / 2 + 0.12;
  const cap = new THREE.Group(); cap.position.y = 1.95;
  const capMat = mat.shell();
  cap.add(mesh(cyl(0.26, 0.27, 56), capMat));
  for (let i = 0; i < 40; i++) {
    const a = (i / 40) * TAU;
    cap.add(mesh(cyl(0.014, 0.23, 8), capMat, Math.cos(a) * 0.262, 0, Math.sin(a) * 0.262));
  }
  const bottleGroup = new THREE.Group(); bottleGroup.add(bottle, label, cap); bottleGroup.position.x = -0.42;
  const p = printedPart({ part: 'lamp', layers: 64, segments: 120, color: '#f09a32', finish: 'resin' });
  p.group.scale.setScalar(0.62); p.group.position.set(0.62, 0, 0.35);
  group.add(bottleGroup, p.group);
  return { group, setColor: p.setColor };
}

function accessories() {
  const group = new THREE.Group();
  const steel = mat.steel(), black = mat.black();
  // scraper
  const scraper = new THREE.Group();
  const blade = new THREE.Shape(); blade.moveTo(-0.17, 0); blade.lineTo(0.17, 0); blade.lineTo(0.42, 0.75); blade.lineTo(-0.42, 0.75); blade.closePath();
  scraper.add(mesh(new THREE.ExtrudeGeometry(blade, { depth: 0.02, bevelEnabled: true, bevelSize: 0.005, bevelThickness: 0.006, bevelSegments: 2 }), steel, 0, 0.05, -0.01));
  const handle = new THREE.MeshPhysicalMaterial({ color: 0x2aa7c7, roughness: 0.4, clearcoat: 0.3 });
  scraper.add(mesh(rbox(0.3, 1.15, 0.2, 0.09), handle, 0, -0.5, 0));
  scraper.add(mesh(rbox(0.315, 0.5, 0.215, 0.09), black, 0, -0.55, 0));
  scraper.rotation.set(-Math.PI / 2, 0, 0.5); scraper.position.set(-0.3, 0.11, 0.1);
  group.add(scraper);
  // hex keys
  [0.05, 0.04, 0.032].forEach((r, i) => {
    const len = 1.35 - i * 0.22;
    const curve = new THREE.CurvePath();
    curve.add(new THREE.LineCurve3(new THREE.Vector3(0, 0, 0), new THREE.Vector3(len, 0, 0)));
    curve.add(new THREE.QuadraticBezierCurve3(new THREE.Vector3(len, 0, 0), new THREE.Vector3(len + 0.1, 0, 0), new THREE.Vector3(len + 0.1, 0, -0.1)));
    curve.add(new THREE.LineCurve3(new THREE.Vector3(len + 0.1, 0, -0.1), new THREE.Vector3(len + 0.1, 0, -0.42)));
    const key = mesh(new THREE.TubeGeometry(curve, 60, r, 6), steel, -0.35, r, 0.62 + i * 0.2);
    group.add(key);
  });
  // spare nozzles
  for (const [x, z] of [[0.72, -0.25], [1.02, -0.05], [1.0, -0.42]]) {
    const n = nozzle(); n.scale.setScalar(1.9); n.rotation.x = Math.PI; n.position.set(x, 0.257, z); group.add(n);
  }
  return { group };
}

function hotend() {
  const group = new THREE.Group();
  const alu = mat.aluminium(), steel = mat.steel();
  const n = nozzle(); n.scale.setScalar(2.2); group.add(n);
  group.add(mesh(rbox(0.72, 0.36, 0.5, 0.03), alu, 0.1, 0.48, 0));
  const heater = mesh(cyl(0.085, 0.6, 28), steel, 0.3, 0.43, 0.04); heater.rotation.x = Math.PI / 2; group.add(heater);
  for (const x of [0.27, 0.33]) group.add(mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3([
    new THREE.Vector3(x, 0.43, -0.2), new THREE.Vector3(x + 0.1, 0.43, -0.55), new THREE.Vector3(x + 0.5, 0.25, -0.6), new THREE.Vector3(x + 0.75, 0.04, -0.1)]), 32, 0.022, 8),
    new THREE.MeshStandardMaterial({ color: 0xc23b32, roughness: 0.55 })));
  group.add(mesh(cyl(0.07, 0.2, 24), steel, 0, 0.74, 0));
  group.add(mesh(cyl(0.16, 1.15, 40), alu, 0, 1.4, 0));
  for (let i = 0; i < 11; i++) group.add(mesh(cyl(0.36, 0.035, 56), alu, 0, 0.86 + i * 0.088, 0));
  group.add(mesh(cyl(0.2, 0.09, 48), alu, 0, 2.02, 0));
  const f = new THREE.Group(); f.add(mesh(rbox(0.8, 0.8, 0.2, 0.05), mat.black()));
  const blades = fan(0.33, mat.black()); blades.position.z = 0.1; f.add(blades);
  f.position.set(-0.85, 0.42, 0.25); f.rotation.set(-0.12, 0.25, 0); group.add(f);
  return { group };
}

function services({ color = '#35b8d8' } = {}) {
  const group = new THREE.Group();
  const gear = printedPart({ part: 'gear', layers: 22, segments: 216, color });
  const vase = printedPart({ part: 'vase', layers: 48, color: '#eceff1', finish: 'matte' });
  vase.group.position.set(-0.62, 0, -0.45); vase.group.scale.setScalar(0.92);
  gear.group.position.set(0.55, 0, 0.4);
  group.add(gear.group, vase.group);
  return { group, setColor: gear.setColor };
}

function spools() {
  const group = new THREE.Group();
  const a = spool({ color: '#35b8d8', label: 'PLA+ 1.75 mm' }); a.group.position.set(0.5, 1, 0.5);
  const b = spool({ color: '#f08a24', finish: 'gloss', label: 'PETG 1.75 mm' }); b.group.position.set(-0.75, 1, -0.45);
  group.add(a.group, b.group);
  return { group };
}

// A value pack: towers of five spools lying flat, all in one colour.
function spoolPack({ spools: count = 5, ...options } = {}) {
  const group = new THREE.Group();
  const one = spool(options);
  const towers = Math.ceil(count / 5), turns = [-0.35, 0.25, -0.6, 0.1, -0.2];
  for (let i = 0; i < count; i++) {
    const item = i ? one.group.clone() : one.group; // the copies share the geometry and the filament
    item.rotation.set(-Math.PI / 2, 0, turns[(i + (i > 4)) % 5]);
    item.position.set((Math.floor(i / 5) - (towers - 1) / 2) * 2.12, 0.345 + (i % 5) * 0.69, 0);
    group.add(item);
  }
  return { group, setColor: one.setColor };
}

// Names match the "3D model" choices in Wagtail.
export const MODELS = {
  printer: (o) => printer({ layers: 46, segments: 120, progress: 0.72, ...o }),
  scanner, spools, resin, accessories, hotend, services,
  pack: spoolPack,
  spool: (o) => { const s = spool(o); s.group.position.y = 1; const g = new THREE.Group(); g.add(s.group); return { ...s, group: g }; },
};
