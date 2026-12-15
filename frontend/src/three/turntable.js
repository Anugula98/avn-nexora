// Product views. One hidden WebGL renderer draws every card into its own 2D canvas,
// so a page with 40 products still uses a single WebGL context (browsers cap them
// at about 16) and draws nothing while nothing moves.
import * as THREE from 'three';
import { addLights, createEnvironment, createRenderer, dispose } from './studio.js';
import { MODELS } from './models.js';

let studio;
const items = new Set();
let raf = 0, last = 0;

function getStudio() {
  if (studio) return studio;
  const renderer = createRenderer(document.createElement('canvas'));
  renderer.setPixelRatio(1);
  const scene = new THREE.Scene();
  scene.environment = createEnvironment(renderer);
  scene.environmentIntensity = 0.7;
  addLights(scene, { shadow: 1024, span: 2.6, keys: 4, radius: 3 }).setKey(1.7);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(30, 30), new THREE.ShadowMaterial({ opacity: 0.42 }));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  const camera = new THREE.PerspectiveCamera(24, 1, 0.1, 100);
  return (studio = { renderer, scene, camera, w: 0, h: 0 });
}

function build(item) {
  const made = item.create();
  const group = new THREE.Group(); group.add(made.group);
  const box = new THREE.Box3().setFromObject(made.group);
  const size = box.getSize(new THREE.Vector3()), mid = box.getCenter(new THREE.Vector3());
  // normalise: stand on the floor, centred, 2 units across
  const k = 2 / Math.max(size.x, size.y, size.z);
  made.group.position.sub(new THREE.Vector3(mid.x, box.min.y, mid.z));
  group.scale.setScalar(k);
  item.model = made; item.group = group; item.size = size.multiplyScalar(k);
}

function draw(item) {
  const s = getStudio(), { canvas } = item;
  const dpr = 2; // also on 1x screens: fine layer lines shimmer without it
  const w = Math.round(canvas.clientWidth * dpr), h = Math.round(canvas.clientHeight * dpr);
  if (!w || !h) return;
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  if (w > s.w || h > s.h) { s.w = Math.max(w, s.w); s.h = Math.max(h, s.h); s.renderer.setSize(s.w, s.h, false); }
  s.renderer.setViewport(0, 0, w, h); s.renderer.setScissor(0, 0, w, h); s.renderer.setScissorTest(true);

  const { size } = item, { camera } = s;
  const half = THREE.MathUtils.degToRad(camera.fov / 2);
  const radius = Math.hypot(size.x, size.y, size.z) / 2;
  const aspect = w / h;
  const dist = (radius / Math.sin(half) / Math.min(1, aspect * 0.95)) * 0.9 / item.zoom;
  const e = item.elevation + item.pitch;
  camera.aspect = aspect; camera.updateProjectionMatrix();
  camera.position.set(0, size.y * 0.47 + Math.sin(e) * dist, Math.cos(e) * dist);
  camera.lookAt(0, size.y * 0.47, 0);
  item.group.rotation.y = item.angle + item.yaw;
  s.scene.add(item.group);
  s.renderer.render(s.scene, camera);
  s.scene.remove(item.group);
  const g = canvas.getContext('2d');
  g.clearRect(0, 0, w, h);
  g.drawImage(s.renderer.domElement, 0, s.h - h, w, h, 0, 0, w, h);
}

function frame(now) {
  raf = 0;
  const dt = Math.min((now - last) / 1000, 0.05); last = now;
  let again = false, built = false;
  for (const item of items) {
    if (!item.visible) continue;
    if (!item.model) {
      if (built) { again = true; continue; } // one new model per frame keeps scrolling smooth
      build(item); built = true; item.dirty = true; item.onReady?.();
    }
    const k = Math.min(1, dt * 7);
    const dy = item.tYaw - item.yaw, dp = item.tPitch - item.pitch;
    if (Math.abs(dy) + Math.abs(dp) > 0.002) {
      item.yaw += dy * k; item.pitch += dp * k; item.dirty = true; again = true;
    }
    if (item.dirty) { item.dirty = false; draw(item); }
  }
  if (again) wake();
}
function wake() {
  if (raf) return;
  if (performance.now() - last > 100) last = performance.now();
  raf = requestAnimationFrame(frame);
}

// `create` returns { group, setColor? }; see MODELS for the built-in ones.
export function addTurntable(canvas, { model, options, create, angle = -0.5, elevation = 0.2, zoom = 1, onReady }) {
  const item = {
    canvas, angle, elevation, zoom, onReady,
    create: create || (() => (MODELS[model] || MODELS.spool)(options)),
    yaw: 0, pitch: 0, tYaw: 0, tPitch: 0, visible: false, dirty: true,
  };
  items.add(item);
  const io = new IntersectionObserver(([e]) => { item.visible = e.isIntersecting; if (item.visible) wake(); }, { rootMargin: '200px' });
  io.observe(canvas);
  const ro = new ResizeObserver(() => { item.dirty = true; wake(); });
  ro.observe(canvas);
  return {
    turn(yaw, pitch = 0) { item.tYaw = yaw; item.tPitch = pitch; wake(); },
    get yaw() { return item.tYaw; },
    setColor(c) { item.model?.setColor?.(c); item.dirty = true; wake(); },
    replace(fn) {
      if (item.group) dispose(item.group);
      item.model = null; item.create = fn; item.dirty = true; wake();
    },
    destroy() { io.disconnect(); ro.disconnect(); items.delete(item); if (item.group) dispose(item.group); },
  };
}

// Optional: use a real scanned or CAD product file uploaded in Wagtail.
export async function loadGlb(url) {
  const { GLTFLoader } = await import('three/examples/jsm/loaders/GLTFLoader.js');
  const { scene } = await new GLTFLoader().loadAsync(url);
  scene.traverse((o) => { if (o.isMesh) o.castShadow = o.receiveShadow = true; });
  return { group: scene };
}
