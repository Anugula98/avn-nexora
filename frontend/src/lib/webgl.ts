// Deliberately free of three.js imports: these checks run in the main bundle, before any 3D code
// is downloaded.

export function isWebGLAvailable(attributes?: WebGLContextAttributes): boolean {
  if (typeof window === "undefined") return false;
  try {
    const canvas = document.createElement("canvas");
    const gl = window.WebGLRenderingContext
      ? canvas.getContext("webgl", attributes) || canvas.getContext("experimental-webgl", attributes)
      : null;
    // Browsers allow only a few live contexts, so release the probe at once.
    (gl as WebGLRenderingContext | null)?.getExtension?.("WEBGL_lose_context")?.loseContext();
    return Boolean(gl);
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
 * Whether to run 3D that the visitor did not ask for. Where this is false the static image stays:
 * reduced motion, data saver, low-power phones, and no (or only software-emulated) WebGL.
 */
export function canRunDecorative3D(): boolean {
  if (typeof window === "undefined") return false;
  if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return false;
  const { connection } = navigator as Navigator & { connection?: { saveData?: boolean } };
  if (connection?.saveData) return false;
  if (isMobileDevice() && navigator.hardwareConcurrency <= 4) return false;
  return isWebGLAvailable({ failIfMajorPerformanceCaveat: true });
}
