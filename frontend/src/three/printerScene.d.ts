export interface PrinterScene {
  total: number;
  setTheme(theme: "light" | "dark"): void;
  setColor(colour: string): void;
  setLayer(layer: number): void;
  setPlaying(playing: boolean): void;
  destroy(): void;
}
export function createPrinterScene(
  canvas: HTMLCanvasElement,
  options: {
    color: string;
    finish?: string;
    part?: string;
    theme?: "light" | "dark";
    onLayer?: (layer: number, total: number) => void;
    reducedMotion?: boolean;
  }
): PrinterScene;
