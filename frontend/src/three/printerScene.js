// The hero: a printer that really prints, layer by layer.
import * as THREE from 'three';
import { addLights, canvasTexture, createEnvironment, createRenderer, dispose } from './studio.js';
import { printer } from './models.js';

const THEMES = {
  dark: { bench: 0x2b3b47, env: 0.88, key: 1.75 },
  light: { bench: 0xdbe4ea, env: 0.95, key: 2 },
};

export function createPrinterScene(canvas, { color, finish, part, theme = 'dark', onLayer, reducedMotion = false }) {
  const small = matchMedia('(max-width: 760px)').matches;
  const renderer = createRenderer(canvas);
  const scene = new THREE.Scene();
  scene.environment = createEnvironment(renderer);
  const camera = new THREE.PerspectiveCamera(27, 1, 0.5, 60);
  const lights = addLights(scene, { shadow: small ? 1024 : 2048, span: 4.6, radius: small ? 2 : 3.5 });

  const fade = canvasTexture(256, 256, (g) => {
    const r = g.createRadialGradient(128, 128, 20, 128, 128, 128);
    r.addColorStop(0, '#fff'); r.addColorStop(0.45, '#c8c8c8'); r.addColorStop(1, '#000');
    g.fillStyle = r; g.fillRect(0, 0, 256, 256);
  });
  const bench = new THREE.Mesh(
    new THREE.CircleGeometry(8.5, 64),
    new THREE.MeshStandardMaterial({ roughness: 0.55, alphaMap: fade, transparent: true }),
  );
  bench.rotation.x = -Math.PI / 2; bench.receiveShadow = true; scene.add(bench);

  const model = printer({ color, finish, part, layerHeight: small ? 0.0203 : 0.0155, segments: small ? 120 : 168 });
  scene.add(model.group);
  const lamp = new THREE.PointLight(0xeaf7ff, 3.2, 3.2, 2); scene.add(lamp);

  const START = 0.64;         // the opening timelapse runs to here, then slows to real speed
  const total = model.layers;
  let progress = reducedMotion ? total * 0.7 : 0;
  let mode = reducedMotion ? 'paused' : 'timelapse';
  let clock = 0, hold = 0, raf = 0, last = 0, visible = true, dead = false;
  let yaw = 0, tYaw = 0, pitch = 0, tPitch = 0, wide = true, lastLayer = -1;

  function apply() {
    model.setProgress(progress);
    lamp.position.set(model.head.position.x, model.gantry.position.y + 0.28, 0.45);
    const layer = Math.min(total, Math.floor(progress) + 1);
    if (layer !== lastLayer) { lastLayer = layer; onLayer?.(layer, total); }
  }
  function aim() {
    const target = new THREE.Vector3(0.45, 1.95, 0);
    const distance = wide ? 12.4 : 13.6;
    const a = 0.42 + yaw, e = 0.27 + pitch;
    camera.position.set(
      target.x + Math.sin(a) * Math.cos(e) * distance,
      target.y + Math.sin(e) * distance,
      target.z + Math.cos(a) * Math.cos(e) * distance,
    );
    camera.lookAt(target);
  }
  function render() { aim(); renderer.render(scene, camera); }

  function step(dt) {
    if (mode === 'timelapse') {
      clock += dt;
      const u = Math.min(clock / 3.6, 1);
      progress = total * START * (1 - (1 - u) ** 3);
      // in a timelapse the head only appears at one point of each layer
      progress = Math.floor(progress) + 0.12;
      if (u === 1) mode = 'printing';
    } else if (mode === 'printing') {
      progress += dt / 2.6;
      if (progress >= total) { progress = total; mode = 'finished'; hold = 0; }
    } else if (mode === 'finished' && (hold += dt) > 7) { mode = 'timelapse'; clock = 0; }
    if (mode !== 'paused') { model.blades.rotation.z -= dt * 22; apply(); }
    yaw += (tYaw - yaw) * Math.min(1, dt * 5);
    pitch += (tPitch - pitch) * Math.min(1, dt * 5);
  }
  function frame(now) {
    raf = 0;
    if (dead || !visible || document.hidden) return;
    // Never negative: `last` can be later than the time of the first frame.
    const dt = Math.max(0, Math.min((now - last) / 1000, 0.05)); last = now;
    step(dt); render();
    const settled = Math.abs(tYaw - yaw) + Math.abs(tPitch - pitch) < 0.001;
    if (mode !== 'paused' || !settled) wake();
  }
  function wake() {
    if (raf || dead) return;
    if (performance.now() - last > 100) last = performance.now();
    raf = requestAnimationFrame(frame);
  }

  const ro = new ResizeObserver(() => {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setPixelRatio(Math.min(devicePixelRatio, small ? 1.75 : 2));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    wide = w > 900;
    // on wide screens the printer sits in the right part of the canvas, beside the headline
    if (wide) camera.setViewOffset(w, h, -w * 0.2, -h * 0.01, w, h); else camera.clearViewOffset();
    camera.fov = wide ? 27 : THREE.MathUtils.clamp(27 * (1.12 / camera.aspect), 25, 40);
    camera.updateProjectionMatrix();
    render();
  });
  ro.observe(canvas);
  const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) wake(); });
  io.observe(canvas);
  const onVis = () => wake();
  document.addEventListener('visibilitychange', onVis);

  let drag = null;
  const down = (e) => { drag = { x: e.clientX, y: e.clientY, yaw: tYaw, pitch: tPitch }; canvas.setPointerCapture(e.pointerId); };
  const move = (e) => {
    if (!drag) return;
    tYaw = THREE.MathUtils.clamp(drag.yaw - (e.clientX - drag.x) * 0.006, -1.5, 1.0);
    if (e.pointerType === 'mouse') tPitch = THREE.MathUtils.clamp(drag.pitch + (e.clientY - drag.y) * 0.004, -0.2, 0.75);
    if (reducedMotion) { yaw = tYaw; pitch = tPitch; }
    wake();
  };
  const up = () => { drag = null; };
  canvas.addEventListener('pointerdown', down);
  canvas.addEventListener('pointermove', move);
  canvas.addEventListener('pointerup', up);
  canvas.addEventListener('pointercancel', up);

  function setTheme(name) {
    const t = THEMES[name] || THEMES.dark;
    bench.material.color.set(t.bench);
    scene.environmentIntensity = t.env; lights.setKey(t.key); wake();
  }
  setTheme(theme); apply(); render(); wake();

  return {
    total,
    setTheme,
    setColor(c) { model.setColor(c); wake(); },
    setLayer(n) { mode = 'paused'; progress = n >= total ? total : n - 0.88; apply(); wake(); },
    setPlaying(on) {
      if (!on) mode = 'paused';
      else if (progress >= total) { mode = 'timelapse'; clock = 0; } else mode = 'printing';
      wake();
    },
    destroy() {
      dead = true; cancelAnimationFrame(raf); ro.disconnect(); io.disconnect();
      document.removeEventListener('visibilitychange', onVis);
      for (const [n, f] of [['pointerdown', down], ['pointermove', move], ['pointerup', up], ['pointercancel', up]]) canvas.removeEventListener(n, f);
      dispose(scene); renderer.dispose();
    },
  };
}
