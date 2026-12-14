import { finishModel, parseModel, type ParsableFormat, type ParsedModel } from "./modelParser";
import type { ParseReply, ParseRequest } from "./modelParser.worker";

function parseInWorker(buffer: ArrayBuffer, format: ParsableFormat, signal: AbortSignal): Promise<ParsedModel> {
  return new Promise((resolve, reject) => {
    const worker = new Worker(new URL("./modelParser.worker.ts", import.meta.url), { type: "module" });
    const stop = () => {
      worker.terminate();
      signal.removeEventListener("abort", cancel);
    };
    const cancel = () => {
      stop();
      reject(new DOMException("Aborted", "AbortError"));
    };
    signal.addEventListener("abort", cancel);
    worker.onmessage = ({ data }: MessageEvent<ParseReply>) => {
      stop();
      if ("model" in data) resolve(data.model);
      else reject(new Error(data.error));
    };
    worker.onerror = () => {
      stop();
      reject(new Error("The model worker failed"));
    };
    const request: ParseRequest = { buffer, format };
    worker.postMessage(request); // copied, not transferred: the 3MF fallback below reads it again
  });
}

/** three's own 3MF loader covers rarer files, but needs the DOM and so blocks the page. */
async function parse3mfOnPage(buffer: ArrayBuffer): Promise<ParsedModel> {
  const [{ ThreeMFLoader }, { Mesh, Vector3 }] = await Promise.all([
    import("three/examples/jsm/loaders/3MFLoader.js"),
    import("three"),
  ]);
  const group = new ThreeMFLoader().parse(buffer);
  group.updateMatrixWorld(true);
  const values: number[] = [];
  const point = new Vector3();
  group.traverse((child) => {
    if (!(child instanceof Mesh)) return;
    const { position } = child.geometry.attributes;
    const index = child.geometry.index;
    for (let i = 0; i < (index ?? position).count; i += 1) {
      point.fromBufferAttribute(position, index ? index.getX(i) : i).applyMatrix4(child.matrixWorld);
      values.push(point.x, point.y, point.z);
    }
  });
  return finishModel(new Float32Array(values));
}

export async function loadModel(url: string, format: ParsableFormat, signal: AbortSignal): Promise<ParsedModel> {
  const response = await fetch(url, { credentials: "include", signal });
  if (!response.ok) throw new Error(`Model request failed (${response.status})`);
  const buffer = await response.arrayBuffer();
  try {
    return typeof Worker === "undefined"
      ? parseModel(buffer, format)
      : await parseInWorker(buffer, format, signal);
  } catch (error) {
    if (signal.aborted || format !== "3mf") throw error;
    return parse3mfOnPage(buffer);
  }
}
