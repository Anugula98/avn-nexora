import type { components } from "@/services/generated/schema";
import { apiRequest } from "@/services/api";
import type { LabelDpi } from "@/services/labels";

export interface PrintAgent {
  id: number;
  name: string;
  status: "pending" | "active" | "revoked";
  agent_version: string;
  last_seen_at: string | null;
  created_at: string;
}

export interface CreatedAgent {
  agent: PrintAgent;
  enrolment_code: string;
  expires_in_minutes: number;
}

export interface LabelPrinter {
  id: number;
  code: string;
  name: string;
  windows_queue: string;
  dpi: LabelDpi;
  media_width_mm: string;
  agent_id: number | null;
  is_active: boolean;
}

/** A print order, with its job's number, template and label count (generated from the API schema). */
export type PrintTask = components["schemas"]["Task"];

const json = (body: unknown) => JSON.stringify(body);

export const listPrintAgents = () => apiRequest<PrintAgent[]>("/labelprint/agents/");
export const createPrintAgent = (name: string) =>
  apiRequest<CreatedAgent>("/labelprint/agents/", { method: "POST", body: json({ name }) });
export const revokePrintAgent = (id: number) =>
  apiRequest<PrintAgent>(`/labelprint/agents/${id}/revoke/`, { method: "POST" });
export const getSigningKey = () => apiRequest<{ public_key: string }>("/labelprint/signing-key/");

export const listLabelPrinters = () => apiRequest<LabelPrinter[]>("/labelprint/printers/");
export const createLabelPrinter = (body: {
  code: string;
  name: string;
  windows_queue: string;
  dpi: LabelDpi;
  media_width_mm: string;
  agent_id: number | null;
}) => apiRequest<LabelPrinter>("/labelprint/printers/", { method: "POST", body: json(body) });
/** The fields a printer edit may send (generated from the API schema). */
export type LabelPrinterChanges = components["schemas"]["PatchedLabelPrinterUpdateRequest"];

export const updateLabelPrinter = (id: number, body: LabelPrinterChanges) =>
  apiRequest<LabelPrinter>(`/labelprint/printers/${id}/`, { method: "PATCH", body: json(body) });

export const listPrintTasks = () => apiRequest<PrintTask[]>("/labelprint/tasks/");
export const queuePrintTask = (body: { label_job_id: number; printer_id: number; reason?: string }) =>
  apiRequest<PrintTask>("/labelprint/tasks/", { method: "POST", body: json(body) });
export const cancelPrintTask = (id: number) =>
  apiRequest<PrintTask>(`/labelprint/tasks/${id}/cancel/`, { method: "POST" });
