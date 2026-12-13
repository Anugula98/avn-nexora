// The home page printer. Plain three.js with named imports, not react-three-fiber: that keeps the
// lazy chunk inside its 150 kB gzip budget. "three/src" is deliberate too: react-three-fiber uses the
// whole "three" build, and sharing that module would bring all of it here.
import {
  AmbientLight, BoxGeometry, CanvasTexture, CircleGeometry, Color,
  CylinderGeometry, DirectionalLight, DoubleSide, Fog, Group, Mesh, MeshBasicMaterial,
  MeshStandardMaterial, NeutralToneMapping, PerspectiveCamera, PlaneGeometry, PMREMGenerator, PointLight, Scene,
  SRGBColorSpace, TorusGeometry, WebGLRenderer, type BufferGeometry, type Material, type Object3D,
} from "three/src/Three.js";
import { heroTimeline } from "./heroTimeline";
import { createBlades, createHub, IMPELLER_HEIGHT, layerRadius } from "./impeller";

const LAYER = 0.036;
type Triple = [number, number, number];

export interface HeroSceneOptions {
  /** Design-system colours, read from the CSS variables. */
  colors: { accent: string; graphite: string; light: string; brass: string };
  maxPixelRatio: number;
  /** The first frame is on the canvas. */
  onReady: () => void;
  /** The scene cannot run, or not fast enough: show the static image again. */
  onFail: () => void;
}

export interface HeroSceneHandle {
  setActive: (active: boolean) => void;
  dispose: () => void;
}

function drawTexture(size: number, paint: (context: CanvasRenderingContext2D) => void) {
  const surface = document.createElement("canvas");
  surface.width = size;
  surface.height = size;
  const context = surface.getContext("2d");
  if (context) paint(context);
  const texture = new CanvasTexture(surface);
  texture.colorSpace = SRGBColorSpace;
  texture.anisotropy = 8;
  return texture;
}

export function createHeroScene(canvas: HTMLCanvasElement, options: HeroSceneOptions): HeroSceneHandle {
  const { colors } = options;
  const renderer = new WebGLRenderer({ canvas, antialias: true });
  renderer.toneMapping = NeutralToneMapping;

  const disposables: { dispose: () => void }[] = [];
  const keep = <T extends { dispose: () => void }>(item: T) => {
    disposables.push(item);
    return item;
  };
  const add = (parent: Object3D, shape: BufferGeometry, look: Material, at: Triple, turn?: Triple) => {
    const mesh = new Mesh(keep(shape), look);
    mesh.position.set(...at);
    if (turn) mesh.rotation.set(...turn);
    parent.add(mesh);
    return mesh;
  };

  const scene = new Scene();
  scene.background = new Color(colors.graphite);
  scene.fog = new Fog(colors.graphite, 11, 19);

  // A few glowing panels stand in for an HDR file as the reflection source.
  const studio = new Scene();
  studio.background = new Color(colors.graphite);
  const panel = (color: string, strength: number, w: number, h: number, at: Triple) => {
    const glow = new Color(color).multiplyScalar(strength);
    const look = keep(new MeshBasicMaterial({ color: glow, side: DoubleSide }));
    add(studio, new PlaneGeometry(w, h), look, at).lookAt(0, 0, 0);
  };
  panel(colors.light, 5, 4, 2, [1, 7, 3]);
  panel(colors.accent, 7, 1.5, 7, [-6, 2, -3]);
  panel(colors.accent, 4, 1.5, 7, [6, 2, -4]);
  panel(colors.light, 2.5, 3, 5, [5, 2, 6]);
  scene.environmentIntensity = 0.85;

  const key = new DirectionalLight(colors.light, 1.7);
  key.position.set(3.5, 6, 5);
  const rim = new DirectionalLight(colors.accent, 2);
  rim.position.set(-5, 3, -5);
  scene.add(new AmbientLight(colors.light, 0.25), key, rim);

  const metal = keep(new MeshStandardMaterial({ color: colors.light, metalness: 1, roughness: 0.25 }));
  const body = keep(new MeshStandardMaterial({ color: new Color(colors.graphite).lerp(new Color(colors.light), 0.09), metalness: 0.4, roughness: 0.38 }));
  const brass = keep(new MeshStandardMaterial({ color: colors.brass, metalness: 1, roughness: 0.3 }));
  const tube = keep(new MeshStandardMaterial({
    color: colors.accent, roughness: 0.35, emissive: colors.accent, emissiveIntensity: 0.25,
  }));

  // Build plate with a printed grid, and a soft contact shadow under the part.
  const gridTexture = keep(drawTexture(512, (context) => {
    context.fillStyle = colors.graphite;
    context.fillRect(0, 0, 512, 512);
    context.globalAlpha = 0.45;
    context.strokeStyle = colors.accent;
    for (let i = 0; i <= 16; i += 1) {
      context.lineWidth = i % 4 === 0 ? 2 : 1;
      context.strokeRect(i * 32, -2, 0, 516);
      context.strokeRect(-2, i * 32, 516, 0);
    }
  }));
  const shadowTexture = keep(drawTexture(128, (context) => {
    const gradient = context.createRadialGradient(64, 64, 18, 64, 64, 64);
    gradient.addColorStop(0, "rgb(0 0 0 / 0.75)");
    gradient.addColorStop(1, "rgb(0 0 0 / 0)");
    context.fillStyle = gradient;
    context.fillRect(0, 0, 128, 128);
  }));
  const flat: Triple = [-Math.PI / 2, 0, 0];
  add(scene, new BoxGeometry(6.4, 0.16, 6.4), body, [0, -0.09, 0]);
  const plateTop = keep(new MeshStandardMaterial({ map: gridTexture, metalness: 0.25, roughness: 0.55 }));
  add(scene, new PlaneGeometry(6.2, 6.2), plateTop, [0, 0, 0], flat);
  const shadow = keep(new MeshBasicMaterial({ map: shadowTexture, transparent: true, depthWrite: false }));
  add(scene, new CircleGeometry(3, 40), shadow, [0, 0.004, 0], flat);
  for (const x of [-3.9, 3.9]) add(scene, new BoxGeometry(0.34, 9, 0.34), body, [x, 3, -3.2]);

  // The part. One uniform hides everything above the current layer; back faces are painted flat,
  // so the cut reads as solid, freshly printed plastic.
  const height = { value: 0 };
  const plastic = keep(new MeshStandardMaterial({
    color: colors.accent, roughness: 0.42, metalness: 0.05, side: DoubleSide, transparent: true,
  }));
  plastic.onBeforeCompile = (shader) => {
    shader.uniforms.uHeight = height;
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying float vLayerY;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvLayerY = position.y;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\nvarying float vLayerY;\nuniform float uHeight;")
      .replace(
        "#include <clipping_planes_fragment>",
        "#include <clipping_planes_fragment>\nif (vLayerY > uHeight) discard;"
      )
      .replace(
        "#include <normal_fragment_maps>",
        `#include <normal_fragment_maps>
        normal = normalize(normal + (viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz
          * sin(vLayerY * ${((Math.PI * 2) / LAYER).toFixed(2)}) * 0.2);`
      )
      .replace(
        "#include <opaque_fragment>",
        `outgoingLight += diffuse * smoothstep(uHeight - 0.09, uHeight, vLayerY) * 0.5;
        if (!gl_FrontFacing) outgoingLight = diffuse * 1.1;
        #include <opaque_fragment>`
      );
  };
  add(scene, createHub(), plastic, [0, 0, 0]);
  add(scene, createBlades(), plastic, [0, 0, 0]);

  // Gantry: rails carry the head; the head's origin is the nozzle tip.
  const gantry = new Group();
  for (const y of [1.25, 1.75]) {
    add(gantry, new CylinderGeometry(0.07, 0.07, 13, 16), metal, [0, y, -0.45], [0, 0, Math.PI / 2]);
  }
  const head = new Group();
  add(head, new CylinderGeometry(0.13, 0.03, 0.2, 20), brass, [0, 0.1, 0]);
  add(head, new CylinderGeometry(0.15, 0.15, 0.1, 6), brass, [0, 0.25, 0]);
  add(head, new BoxGeometry(0.5, 0.26, 0.42), metal, [0, 0.43, 0]);
  add(head, new BoxGeometry(0.85, 0.25, 0.7), body, [0, 0.64, 0]);
  add(head, new BoxGeometry(1.15, 1.5, 0.85), body, [0, 1.35, 0]);
  add(head, new TorusGeometry(0.36, 0.035, 10, 40), tube, [0, 1.4, 0.43]);
  add(head, new CylinderGeometry(0.11, 0.11, 0.06, 24), metal, [0, 1.4, 0.45], [Math.PI / 2, 0, 0]);
  for (let i = 0; i < 7; i += 1) {
    const angle = (i / 7) * Math.PI * 2;
    const at: Triple = [Math.cos(angle) * 0.22, 1.4 + Math.sin(angle) * 0.22, 0.44];
    add(head, new BoxGeometry(0.2, 0.07, 0.02), metal, at, [0, 0, angle + 0.6]);
  }
  add(head, new CylinderGeometry(0.06, 0.06, 2.4, 14), tube, [0, 3.2, 0]);
  const heat = new PointLight(colors.light, 2, 2);
  heat.position.set(0, 0.05, 0.25);
  head.add(heat);
  gantry.add(head);
  scene.add(gantry);

  const camera = new PerspectiveCamera(32, 1, 0.1, 40);
  const pointer = { x: 0, y: 0 };
  const eased = { x: 0, y: 0 };
  const clamp = (value: number) => Math.max(-1, Math.min(1, value));
  const onPointer = (event: PointerEvent) => {
    const box = canvas.getBoundingClientRect();
    pointer.x = clamp(((event.clientX - box.left) / box.width) * 2 - 1);
    pointer.y = clamp(((event.clientY - box.top) / box.height) * 2 - 1);
  };
  window.addEventListener("pointermove", onPointer, { passive: true });

  let pixelRatio = Math.min(window.devicePixelRatio || 1, options.maxPixelRatio);
  const resize = () => {
    const { clientWidth, clientHeight } = canvas;
    if (!clientWidth || !clientHeight) return;
    renderer.setPixelRatio(pixelRatio);
    renderer.setSize(clientWidth, clientHeight, false);
    camera.aspect = clientWidth / clientHeight;
    camera.updateProjectionMatrix();
  };
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  resize();

  let frame = 0;
  let last = 0;
  let elapsed = 4; // start with part of the base already printed
  let lift = 0;
  let ready = false;
  let disposed = false;
  let sampled = 0;
  let sampledMs = 0;

  // Prepared in steps, with shaders compiled in the background: in one go it froze the page for
  // almost a second on an integrated GPU.
  let wanted = false;
  let prepared = false;
  const pause = () => new Promise((resolve) => setTimeout(resolve));
  async function prepare() {
    await pause();
    if (disposed) return;
    const pmrem = new PMREMGenerator(renderer);
    scene.environment = keep(pmrem.fromScene(studio)).texture;
    pmrem.dispose();
    await pause();
    if (disposed) return;
    await renderer.compileAsync(scene, camera);
    if (disposed) return;
    prepared = true;
    setActive(wanted);
  }
  prepare().catch(() => {
    if (!disposed) options.onFail();
  });

  function setActive(active: boolean) {
    if (disposed) return;
    wanted = active;
    if (!prepared) return;
    if (active && !frame) {
      last = 0;
      frame = requestAnimationFrame(draw);
    } else if (!active && frame) {
      cancelAnimationFrame(frame);
      frame = 0;
    }
  }

  /** Keep a smooth frame rate: drop resolution first, then give up in favour of the image. */
  function watchFrameRate(step: number) {
    if (step > 500) return;
    sampled += 1;
    sampledMs += step;
    if (sampled < 90) return;
    const average = sampledMs / sampled;
    sampled = 0;
    sampledMs = 0;
    if (average > 24 && pixelRatio > 1) {
      pixelRatio = 1;
      resize();
    } else if (average > 45) {
      setActive(false);
      options.onFail();
    }
  }

  function draw(now: number) {
    frame = requestAnimationFrame(draw);
    const step = last ? now - last : 16;
    last = now;
    const delta = Math.min(step, 100) / 1000;
    elapsed += delta;

    const { progress, opacity, printing } = heroTimeline(elapsed);
    const y = Math.max(LAYER, Math.ceil((progress * IMPELLER_HEIGHT) / LAYER) * LAYER);
    height.value = y;
    plastic.opacity = opacity;
    shadow.opacity = opacity;

    // Spiral over the layer: round and round while sweeping between bore and rim.
    const sweep = 0.5 + 0.5 * Math.sin(elapsed * 1.7);
    const radius = printing ? 0.3 + (layerRadius(y) - 0.3) * sweep : 0;
    const follow = Math.min(1, delta * 9);
    lift += ((printing ? 0 : 1.1) - lift) * Math.min(1, delta * 3);
    head.position.x += (Math.cos(elapsed * 2.6) * radius - head.position.x) * follow;
    gantry.position.z += (Math.sin(elapsed * 2.6) * radius - gantry.position.z) * follow;
    gantry.position.y = y + 0.02 + lift;
    heat.intensity = printing ? 2 : 0.4;

    eased.x += (pointer.x - eased.x) * Math.min(1, delta * 2.5);
    eased.y += (pointer.y - eased.y) * Math.min(1, delta * 2.5);
    const distance = camera.aspect < 1.1 ? 11.5 : 10.4;
    const orbit = 0.42 + eased.x * 0.16;
    camera.position.set(Math.sin(orbit) * distance, 3.5 - eased.y * 0.5, Math.cos(orbit) * distance);
    camera.lookAt(0, 1.75, 0);
    renderer.render(scene, camera);

    if (ready) {
      watchFrameRate(step);
    } else {
      ready = true;
      options.onReady();
    }
  }

  const onLost = (event: Event) => {
    event.preventDefault();
    setActive(false);
    if (!disposed) options.onFail();
  };
  canvas.addEventListener("webglcontextlost", onLost);

  return {
    setActive,
    dispose() {
      setActive(false);
      disposed = true;
      window.removeEventListener("pointermove", onPointer);
      canvas.removeEventListener("webglcontextlost", onLost);
      observer.disconnect();
      disposables.forEach((item) => item.dispose());
      renderer.dispose();
    },
  };
}
