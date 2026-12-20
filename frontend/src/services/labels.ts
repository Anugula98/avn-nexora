import { apiRequest } from "@/services/api";
import type { Layout } from "@/lib/labelLayout";
import type { components } from "@/services/generated/schema";

export type LabelCategory = "mrp" | "barcode" | "product" | "shipping" | "a4" | "warranty" | "batch";

export interface LabelTemplate {
  id: number;
  code: string;
  name: string;
  category: LabelCategory;
  width_mm: string;
  height_mm: string;
  is_system: boolean;
  is_active: boolean;
  is_published?: boolean;
}

export interface LabelTemplateVersion {
  id: number;
  version: number;
  status: "draft" | "published" | "archived";
  width_mm: string;
  height_mm: string;
  schema_json: Layout;
  published_at: string | null;
  created_at: string;
}

export interface LabelTemplateDetail extends LabelTemplate {
  versions: LabelTemplateVersion[];
}

export interface LabelJobSummary {
  id: number;
  job_number: string;
  status: "created" | "rendered";
  template: string;
  labels: number;
  created_at: string;
}

export interface LabelJob extends Omit<LabelJobSummary, "labels"> {
  template_version_number: number;
  declarations: Record<string, string>;
  warnings: string[];
  items: { variant_id: number; copies: number; data_snapshot: Record<string, string> }[];
  events: { action: "rendered" | "reprinted"; copies_total: number; output: LabelOutput; reason: string; created_at: string }[];
}

export interface BarcodeLookup {
  id: number;
  sku: string;
  brand_name: string;
  product_name: string;
  variant_name: string;
  barcode: string;
  barcode_active: boolean;
  mrp_inr: string | null;
}

const json = (body: unknown) => JSON.stringify(body);

export const listLabelTemplates = () => apiRequest<LabelTemplate[]>("/labels/templates/");

export const createLabelTemplate = (body: {
  code: string;
  name: string;
  category: LabelCategory;
  width_mm: string;
  height_mm: string;
}) => apiRequest<LabelTemplate>("/labels/templates/", { method: "POST", body: json(body) });

export const getLabelTemplate = (id: number) => apiRequest<LabelTemplateDetail>(`/labels/templates/${id}/`);

export const saveLabelDraft = (id: number, body: { layout: Layout; width_mm: string; height_mm: string }) =>
  apiRequest<LabelTemplateVersion>(`/labels/templates/${id}/draft/`, { method: "PUT", body: json(body) });

export const publishLabelTemplate = (id: number) =>
  apiRequest<LabelTemplateVersion>(`/labels/templates/${id}/publish/`, { method: "POST" });

/** A one-label PDF with sample data. Nothing is saved. */
export const previewLabelTemplate = (id: number, layout: Layout) =>
  apiRequest<Blob>(`/labels/templates/${id}/preview/`, { method: "POST", body: json({ layout }), asBlob: true });

export const listLabelJobs = () => apiRequest<LabelJobSummary[]>("/labels/jobs/");

export const createLabelJob = (
  body: {
    template_code: string;
    items: { variant_id: number; copies: number }[];
    declarations?: Record<string, string>;
  },
  idempotencyKey: string
) =>
  apiRequest<LabelJob>("/labels/jobs/", {
    method: "POST",
    body: json(body),
    headers: { "Idempotency-Key": idempotencyKey },
  });

export const getLabelJob = (id: number) => apiRequest<LabelJob>(`/labels/jobs/${id}/`);

export type LabelOutput = "pdf" | "zpl";
export type LabelDpi = 203 | 300 | 600;

/** `output` and `dpi` go in the query: "format" is reserved by the server's content negotiation. */
export const printLabelJob = (id: number, output: LabelOutput = "pdf", dpi: LabelDpi = 203) =>
  apiRequest<Blob>(`/labels/jobs/${id}/print/?output=${output}&dpi=${dpi}`, { method: "POST", asBlob: true });

export const reprintLabelJob = (id: number, reason: string, output: LabelOutput = "pdf", dpi: LabelDpi = 203) =>
  apiRequest<Blob>(`/labels/jobs/${id}/reprint/?output=${output}&dpi=${dpi}`, {
    method: "POST",
    body: json({ reason }),
    asBlob: true,
  });

export const lookupBarcode = (value: string) =>
  apiRequest<BarcodeLookup>(`/labels/barcodes/lookup/?value=${encodeURIComponent(value)}`);

export const assignBarcode = (body: { variant_id: number; value?: string; barcode_type?: "ean13" | "code128" }) =>
  apiRequest<{ id: number; variant_id: number; value: string; is_primary: boolean }>(
    "/labels/barcodes/assign/",
    { method: "POST", body: json(body) }
  );

/** A variant offered by the picker on the print screens (generated from the API schema). */
export type VariantChoice = components["schemas"]["VariantChoice"];

export const searchLabelVariants = (q: string, signal?: AbortSignal) =>
  apiRequest<VariantChoice[]>(`/labels/variants/?q=${encodeURIComponent(q)}`, { signal });

/** Names a layout may use, from the server's one list (generated from the API schema). */
export const listLabelVariables = () =>
  apiRequest<components["schemas"]["LabelVariable"][]>("/labels/variables/");
