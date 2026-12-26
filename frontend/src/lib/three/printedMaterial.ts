import { MeshStandardMaterial, type WebGLProgramParametersWithUniforms } from "three";

/**
 * Plastic with the lines of the printed layers. It can also leave out one side of a plane
 * (`cutSide` 1 or -1, at `cutY`); the caller must then close the opening with a cut face.
 */
export class PrintedMaterial extends MeshStandardMaterial {
  private readonly own = { uPitch: { value: 0 }, uCutSide: { value: 0 }, uCutY: { value: 0 } };

  /** Distance between two lines, in the units of the model. 0 draws no lines. */
  get linePitch() { return this.own.uPitch.value; }
  set linePitch(value: number) { this.own.uPitch.value = value; }
  get cutSide() { return this.own.uCutSide.value; }
  set cutSide(value: number) { this.own.uCutSide.value = value; }
  get cutY() { return this.own.uCutY.value; }
  set cutY(value: number) { this.own.uCutY.value = value; }

  override onBeforeCompile(shader: WebGLProgramParametersWithUniforms) {
    Object.assign(shader.uniforms, this.own);
    shader.vertexShader = shader.vertexShader
      .replace("void main() {", "varying vec3 vPart;\nvarying float vSteep;\nvoid main() {\n  vPart = position;\n  vSteep = abs(normal.z);");
    shader.fragmentShader = shader.fragmentShader
      .replace("void main() {", `varying vec3 vPart;
varying float vSteep;
uniform float uPitch;
uniform float uCutSide;
uniform float uCutY;
void main() {
  if (uCutSide != 0.0 && (vPart.y - uCutY) * uCutSide > 0.0) discard;`)
      .replace("#include <color_fragment>", `#include <color_fragment>
  if (uPitch > 0.0) {
    float layer = vPart.z / uPitch;
    // Lines thinner than a screen pixel would shimmer, so they fade out; flat tops have none.
    float seen = 1.0 - smoothstep(0.25, 0.6, fwidth(layer));
    float side = 1.0 - min(1.0, vSteep * 1.6);
    diffuseColor.rgb *= 1.0 + seen * max(side, 0.0) * 0.2 * sin(layer * 6.2832);
  }`);
  }

  override customProgramCacheKey() {
    return "printed-layers";
  }
}
