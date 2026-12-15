import type { Group } from "three";

export interface TurntableModel {
  group: Group;
  setColor?: (colour: string) => void;
}
export interface Turntable {
  turn(yaw: number, pitch?: number): void;
  readonly yaw: number;
  setColor(colour: string): void;
  replace(create: () => TurntableModel): void;
  destroy(): void;
}
export interface TurntableOptions {
  model?: string;
  options?: Record<string, unknown>;
  create?: () => TurntableModel;
  angle?: number;
  elevation?: number;
  zoom?: number;
  onReady?: () => void;
}
export function addTurntable(canvas: HTMLCanvasElement, options: TurntableOptions): Turntable;
export function loadGlb(url: string): Promise<TurntableModel>;
