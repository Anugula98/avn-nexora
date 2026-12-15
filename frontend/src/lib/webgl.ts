// Deliberately free of three.js imports: these checks run in the main bundle, before any 3D code
// is downloaded.

// WebGL drawn by the processor: one frame can take over half a second and block the whole page.
const SOFTWARE_RENDERER = /swiftshader|llvmpipe|softpipe|software|basic render/i;

function isSoftwareRenderer(gl: WebGLRenderingContext): boolean {
  const info = gl.getExtension?.("WEBGL_debug_renderer_info");
  return Boolean(info) && SOFTWARE_RENDERER.test(String(gl.getParameter(info!.UNMASKED_RENDERER_WEBGL)));
}

export function isWebGLAvailable(attributes?: WebGLContextAttributes): boolean {
  if (typeof window === "undefined") return false;
  try {
    const canvas = document.createElement("canvas");
    const gl = window.WebGLRenderingContext
      ? canvas.getContext("webgl", attributes) || canvas.getContext("experimental-webgl", attributes)
      : null;
    // Some browsers hand out software WebGL even when asked not to, so check the renderer as well.
    const tooSlow = Boolean(gl && attributes?.failIfMajorPerformanceCaveat) && isSoftwareRenderer(gl as WebGLRenderingContext);
    // Browsers allow only a few live contexts, so release the probe at once.
    (gl as WebGLRenderingContext | null)?.getExtension?.("WEBGL_lose_context")?.loseContext();
    return Boolean(gl) && !tooSlow;
  } catch {
    return false;
  }
}

export function isMobileDevice(): boolean {
  return window.matchMedia?.("(pointer: coarse)").matches ?? false;
}

/** Upper device-pixel-ratio limit for every canvas. */
export function maxPixelRatio(): number {
  return isMobileDevice() ? 1.5 : 2;
}

/**
 * Whether storefront 3D runs on this device. Where this is false the static image stays:
 * reduced motion, data saver, low-power phones, and no (or only software-emulated) WebGL.
 */
export function canRun3D(): boolean {
  if (typeof window === "undefined") return false;
  if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return false;
  const { connection } = navigator as Navigator & { connection?: { saveData?: boolean } };
  if (connection?.saveData) return false;
  if (isMobileDevice() && navigator.hardwareConcurrency <= 4) return false;
  return isWebGLAvailable({ failIfMajorPerformanceCaveat: true });
}
