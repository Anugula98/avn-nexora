import { parseModel, type ParsableFormat, type ParsedModel } from "./modelParser";

export interface ParseRequest {
  buffer: ArrayBuffer;
  format: ParsableFormat;
}
export type ParseReply = { model: ParsedModel } | { error: string };

self.onmessage = ({ data }: MessageEvent<ParseRequest>) => {
  const reply = (message: ParseReply, transfer: Transferable[] = []) =>
    self.postMessage(message, { transfer });
  try {
    const model = parseModel(data.buffer, data.format);
    reply({ model }, [model.positions.buffer, model.normals.buffer, model.overhang.buffer]);
  } catch (error) {
    reply({ error: error instanceof Error ? error.message : "Could not read the model" });
  }
};
