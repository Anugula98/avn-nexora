import { apiRequest, NETWORK_ERROR_MESSAGE } from "./api";

export interface ModelAnalysisResult {
  bounding_box_mm?: { x: number; y: number; z: number };
  volume_mm3?: number;
  volume_cm3?: number;
  surface_area_mm2?: number;
  triangle_count?: number;
  is_watertight?: boolean;
  non_manifold_edges?: number;
  repair_applied?: boolean;
  compatible_printers?: Array<{ id: number; name: string }>;
  fits_any_printer?: boolean;
  warnings?: string[];
}

export interface ModelFileDto {
  id: string;
  original_name: string;
  size_bytes: number;
  format: "stl" | "3mf" | "obj" | "step";
  declared_mime_type: string;
  status: "pending_upload" | "uploaded" | "manual_review_only" | "rejected" | "expired";
  rejection_reason: string;
  manual_review_required: boolean;
  analysis_status: "pending" | "ok" | "warning" | "failed" | "quarantined";
  analysis_result: ModelAnalysisResult;
  analysis_error: string;
  analyzed_at: string | null;
  checksum_sha256: string;
  expires_at: string | null;
  uploaded_at: string | null;
  created_at: string;
}

export interface PrintMaterialOption {
  id: number;
  name: string;
  code: string;
  description: string;
  /** Two or three words on its button. */
  note?: string;
  density_g_cm3?: string | null;
  supports_allowed: boolean;
}

export interface PrintColorOption {
  id: number;
  name: string;
  hex_code: string;
  material_ids: number[];
}

export interface PrintLayerHeightOption {
  id: number;
  label: string;
  height_mm: string;
  note?: string;
  material_ids: number[];
}

export interface PrintInfillOption {
  id: number;
  label: string;
  percentage: number;
  note?: string;
  material_ids: number[];
}

export interface PrintFinishOption {
  id: number;
  name: string;
  description: string;
  material_ids: number[];
}

export interface PrintDeliveryOption {
  id: number;
  name: string;
  code: string;
  estimated_days_label: string;
}

export interface PrinterProfileDto {
  id: number;
  name: string;
  build_volume_x_mm: number;
  build_volume_y_mm: number;
  build_volume_z_mm: number;
}

export interface PrintOptionsResponse {
  materials: PrintMaterialOption[];
  colors: PrintColorOption[];
  layer_heights: PrintLayerHeightOption[];
  infill_options: PrintInfillOption[];
  finish_options: PrintFinishOption[];
  delivery_options: PrintDeliveryOption[];
  printers: PrinterProfileDto[];
}

export interface ModelConfigurationDto {
  id: string;
  model_file: string;
  material: number;
  material_name: string;
  color: number;
  color_name: string;
  layer_height: number;
  layer_height_label: string;
  infill: number;
  infill_label: string;
  finish: number;
  finish_name: string;
  delivery_option: number;
  delivery_option_name: string;
  supports_enabled: boolean;
  quantity: number;
  scale_percent: string;
  scaled_dimensions_mm: { x: number; y: number; z: number } | Record<string, never>;
  fits_any_printer: boolean;
  notes: string;
  created_at: string;
}

export interface InitUploadResponse {
  file: ModelFileDto;
  upload_url: string;
  upload_method: string;
  expires_in: number;
}

export function estimateSavedPrint(configurationId: string) {
  return apiRequest<{ breakdown: { total_inr: string } }>("/pricing/estimate/", {
    method: "POST", body: JSON.stringify({ configuration_id: configurationId }),
  });
}

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost/api/v1";

function resolveUrl(pathOrUrl: string): string {
  if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl;
  if (pathOrUrl.startsWith("/api/v1/")) {
    return `${API_BASE}${pathOrUrl.slice("/api/v1".length)}`;
  }
  return `${API_BASE}${pathOrUrl.startsWith("/") ? "" : "/"}${pathOrUrl}`;
}

export function computeScaledDimensions(
  baseDims: { x: number; y: number; z: number } | undefined,
  scalePercent: number
): { x: number; y: number; z: number } | null {
  if (!baseDims || !Number.isFinite(scalePercent) || scalePercent <= 0) return null;
  const factor = scalePercent / 100;
  return {
    x: Number((baseDims.x * factor).toFixed(2)),
    y: Number((baseDims.y * factor).toFixed(2)),
    z: Number((baseDims.z * factor).toFixed(2)),
  };
}

export function checkFitsAnyPrinter(
  dims: { x: number; y: number; z: number } | null,
  printers: PrinterProfileDto[]
): boolean {
  if (!dims || printers.length === 0) return true;
  return printers.some((p) => {
    if (p.build_volume_x_mm <= 0 || p.build_volume_y_mm <= 0 || p.build_volume_z_mm <= 0) {
      return false;
    }
    return (
      (dims.x <= p.build_volume_x_mm &&
        dims.y <= p.build_volume_y_mm &&
        dims.z <= p.build_volume_z_mm) ||
      (dims.y <= p.build_volume_x_mm &&
        dims.x <= p.build_volume_y_mm &&
        dims.z <= p.build_volume_z_mm)
    );
  });
}

export async function getPrintOptions(): Promise<PrintOptionsResponse> {
  return apiRequest<PrintOptionsResponse>("/printing/options/");
}

export async function initModelUpload(file: File): Promise<InitUploadResponse> {
  return apiRequest<InitUploadResponse>("/printing/uploads/init/", {
    method: "POST",
    body: JSON.stringify({
      original_name: file.name,
      size_bytes: file.size,
      declared_mime_type: file.type || "application/octet-stream",
    }),
  });
}

export async function uploadFileToSignedUrl(
  uploadUrl: string,
  file: File
): Promise<void> {
  const target = resolveUrl(uploadUrl);
  let res: Response;
  try {
    res = await fetch(target, {
      method: "PUT",
      headers: {
        "Content-Type": file.type || "application/octet-stream",
      },
      body: file,
      credentials: target.startsWith(API_BASE) ? "include" : "omit",
    });
  } catch {
    throw new Error(NETWORK_ERROR_MESSAGE);
  }
  if (!res.ok) {
    // Prefer the server's reason (for example "not a valid STL file") over a bare status code.
    const detail = await res
      .json()
      .then((body: { detail?: unknown }) => (typeof body?.detail === "string" ? body.detail : ""))
      .catch(() => "");
    throw new Error(detail || `Upload failed with status ${res.status}`);
  }
}

export async function completeModelUpload(fileId: string): Promise<ModelFileDto> {
  return apiRequest<ModelFileDto>(`/printing/files/${fileId}/complete/`, {
    method: "POST",
  });
}

export async function getModelFile(fileId: string): Promise<ModelFileDto> {
  return apiRequest<ModelFileDto>(`/printing/files/${fileId}/`);
}

export async function getModelDownloadUrl(fileId: string): Promise<string> {
  const res = await apiRequest<{ download_url: string; expires_in: number }>(
    `/printing/files/${fileId}/download-url/`
  );
  return resolveUrl(res.download_url);
}

export async function configureModelFile(
  fileId: string,
  payload: {
    material_id: number;
    color_id: number;
    layer_height_id: number;
    infill_id: number;
    finish_id: number;
    delivery_option_id: number;
    supports_enabled: boolean;
    quantity: number;
    scale_percent: number;
    notes?: string;
  }
): Promise<ModelConfigurationDto> {
  return apiRequest<ModelConfigurationDto>(`/printing/files/${fileId}/configure/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
