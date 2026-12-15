// Studio lighting, surface textures and materials shared by every 3D view.
// Everything is generated in code, so there are no HDR or texture files to host.
import * as THREE from 'three';

export function createRenderer(canvas, { alpha = true } = {}) {
  const renderer = new THREE.WebGLRenderer({ canvas, alpha, antialias: true, powerPreference: 'high-performance' });
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  // "Neutral" keeps filament colours close to their hex values; ACES would shift them.
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.0;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap; // this type honours light.shadow.radius
  return renderer;
}

// A photo studio: dim walls with bright softboxes. Metals and plastics reflect it.
export function createEnvironment(renderer) {
  const room = new THREE.Scene();
  const wall = new THREE.Mesh(
    new THREE.BoxGeometry(20, 12, 20),
    new THREE.MeshBasicMaterial({ color: new THREE.Color(0.11, 0.135, 0.16), side: THREE.BackSide }),
  );
  room.add(wall);
  const box = (x, y, z, w, h, power, tint = [1, 1, 1]) => {
    const m = new THREE.Mesh(
      new THREE.PlaneGeometry(w, h),
      new THREE.MeshBasicMaterial({ color: new THREE.Color(...tint.map((c) => c * power)), side: THREE.DoubleSide }),
    );
    m.position.set(x, y, z);
    m.lookAt(0, 0, 0);
    room.add(m);
  };
  box(-1, 5.8, 1, 6, 3.4, 5);
  box(-8, 2.5, 4, 3, 7, 7, [1, 0.96, 0.9]);
  box(8.5, 2, 1, 1.6, 8, 9, [0.82, 0.94, 1]);
  box(3, 2, -9, 9, 2, 3, [0.7, 0.9, 1]);
  box(3.5, 0.5, 9.2, 2.6, 5, 2.2);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const texture = pmrem.fromScene(room, 0.03).texture;
  pmrem.dispose();
  room.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); });
  return texture;
}

function canvasTexture(w, h, draw, { srgb = false, repeat } = {}) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); }
  t.anisotropy = 8;
  return t;
}
export { canvasTexture };

let grain, brushed;
function grainTexture() {
  return (grain ||= canvasTexture(256, 256, (g, w, h) => {
    const d = g.createImageData(w, h);
    for (let i = 0; i < d.data.length; i += 4) {
      d.data[i] = d.data[i + 1] = d.data[i + 2] = 90 + Math.random() * 165;
      d.data[i + 3] = 255;
    }
    g.putImageData(d, 0, 0);
  }, { repeat: [4, 4] }));
}
function brushedTexture() {
  return (brushed ||= canvasTexture(256, 256, (g, w, h) => {
    g.fillStyle = '#b4b4b4'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 1500; i++) {
      const v = 130 + Math.random() * 120;
      g.fillStyle = `rgba(${v},${v},${v},.35)`;
      g.fillRect(0, Math.random() * h, w, Math.random() * 1.6);
    }
  }, { repeat: [1, 2] }));
}

let speckle;
function speckleTexture() { // coarse texture of a powder-coated PEI build plate
  return (speckle ||= canvasTexture(512, 512, (g) => {
    g.fillStyle = '#a9a9a9'; g.fillRect(0, 0, 512, 512);
    for (let i = 0; i < 26000; i++) {
      const v = Math.random() > 0.5 ? 255 : 70;
      g.fillStyle = `rgba(${v},${v},${v},${0.12 + Math.random() * 0.4})`;
      g.beginPath(); g.arc(Math.random() * 512, Math.random() * 512, 0.6 + Math.random() * 1.5, 0, 7); g.fill();
    }
  }, { repeat: [3, 3] }));
}

export const mat = {
  aluminium: () => new THREE.MeshStandardMaterial({ color: 0xb9c2c9, metalness: 1, roughness: 0.42, roughnessMap: brushedTexture() }),
  steel: () => new THREE.MeshStandardMaterial({ color: 0xd5dade, metalness: 1, roughness: 0.16 }),
  brass: () => new THREE.MeshStandardMaterial({ color: 0xd9a441, metalness: 1, roughness: 0.24 }),
  powder: () => new THREE.MeshStandardMaterial({ color: 0x20262c, metalness: 0.25, roughness: 0.62, bumpMap: grainTexture(), bumpScale: 0.35 }),
  shell: () => new THREE.MeshPhysicalMaterial({ color: 0xdfe5e9, roughness: 0.42, clearcoat: 0.25, clearcoatRoughness: 0.4 }),
  black: () => new THREE.MeshPhysicalMaterial({ color: 0x0c0f12, roughness: 0.46, clearcoat: 0.35, clearcoatRoughness: 0.22 }),
  rubber: () => new THREE.MeshStandardMaterial({ color: 0x15181b, roughness: 0.88 }),
  glass: () => new THREE.MeshPhysicalMaterial({ color: 0x05080c, roughness: 0.04, clearcoat: 1, clearcoatRoughness: 0.02 }),
  pei: () => new THREE.MeshStandardMaterial({ color: 0xc79a4a, map: speckleTexture(), metalness: 0.7, roughness: 0.46, bumpMap: speckleTexture(), bumpScale: 1.6 }),
  ptfe: () => new THREE.MeshPhysicalMaterial({ color: 0xf2f6f8, roughness: 0.3, clearcoat: 0.5, transparent: true, opacity: 0.82 }),
};

// How each filament family catches the light.
const FINISH = {
  matte: { roughness: 0.82, clearcoat: 0, sheen: 0.3, sheenRoughness: 0.8 },
  satin: { roughness: 0.42, clearcoat: 0.25, clearcoatRoughness: 0.45 },
  gloss: { roughness: 0.2, clearcoat: 0.9, clearcoatRoughness: 0.12 },
  resin: { roughness: 0.08, clearcoat: 1, clearcoatRoughness: 0.04 },
};
export function filament(color, finish = 'satin') {
  return new THREE.MeshPhysicalMaterial({ color, side: THREE.DoubleSide, ...(FINISH[finish] || FINISH.satin) });
}

// `keys` splits the main light into a small cluster. More keys give softer, more
// natural shadow edges; cards use several because they are only drawn on demand.
export function addLights(scene, { shadow = 1024, span = 4, keys = 1, radius = 3 } = {}) {
  const list = [];
  for (let i = 0; i < keys; i++) list.push(keyLight(scene, shadow, span, radius, i, keys));
  const rim = new THREE.DirectionalLight(0x9fdcff, 1.3);
  rim.position.set(5, 3.5, -6);
  scene.add(rim);
  return { setKey: (power) => list.forEach((l) => { l.intensity = power / keys; }) };
}

function keyLight(scene, shadow, span, radius, i, keys) {
  const key = new THREE.DirectionalLight(0xfff8f1, 2 / keys);
  const a = (i / keys) * Math.PI * 2, r = keys > 1 ? 0.75 : 0;
  key.position.set(-5 + Math.cos(a) * r, 8 + Math.sin(a) * r * 0.5, 4.2 + Math.sin(a) * r);
  key.castShadow = true;
  key.shadow.mapSize.set(shadow, shadow);
  Object.assign(key.shadow.camera, { left: -span, right: span, top: span, bottom: -span, near: 1, far: 22 });
  key.shadow.radius = radius;
  key.shadow.bias = -0.0004;
  key.shadow.normalBias = 0.012;
  scene.add(key);
  return key;
}

export function dispose(root) {
  root.traverse((o) => {
    o.geometry?.dispose();
    const ms = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
    ms.forEach((m) => m.dispose());
  });
}
