import { apiRequest } from "@/services/api";

export interface ResolvedVariantMedia {
  variant_id: number;
  sku: string;
  source: "variant" | "product_fallback" | "category_placeholder" | "website_placeholder" | "none";
  is_generic_illustration: boolean;
  asset_code: string;
  url: string;
  alt_text: string;
}

export interface MediaFolder {
  id: number;
  code: string;
  name: string;
  folder_path: string;
  is_active: boolean;
}

export interface MediaAsset {
  id: number;
  asset_code: string;
  name: string;
  folder: number | null;
  folder_path: string;
  provider: string;
  public_id: string;
  secure_url: string;
  resource_type: "image" | "video" | "raw";
  format: string;
  width: number | null;
  height: number | null;
  alt_text: string;
  upload_status: string;
  verification_status: string;
  is_active: boolean;
}

export interface SignedUploadParams {
  cloud_name: string;
  api_key: string;
  timestamp: number;
  signature: string;
  folder: string;
  resource_type: string;
  type: string;
  public_id: string;
}

export interface MediaReportSummary {
  total_assets: number;
  total_storage_bytes: number;
  products_total: number;
  products_with_primary_media: number;
  products_missing_primary_media: number;
  variants_total: number;
  variants_with_primary_media: number;
  variants_missing_primary_media: number;
  categories_total: number;
  categories_with_media: number;
  brands_total: number;
  brands_with_media: number;
  duplicate_checksum_groups: number;
  unused_assets_count: number;
  pending_rights_verification: number;
  failed_uploads: number;
  large_files_over_10mb: number;
}

export const mediaApi = {
  resolveVariantImage: (variantId: number, preset = "product-detail") =>
    apiRequest<ResolvedVariantMedia>(
      `/media/resolve/variant/${variantId}/?preset=${encodeURIComponent(preset)}`
    ),

  listFolders: () => apiRequest<MediaFolder[]>("/admin/media/folders/"),

  listAssets: (params?: { folder?: string; q?: string }) => {
    const query = new URLSearchParams();
    if (params?.folder) query.set("folder", params.folder);
    if (params?.q) query.set("q", params.q);
    const qs = query.toString();
    return apiRequest<MediaAsset[]>(`/admin/media/assets/${qs ? `?${qs}` : ""}`);
  },

  requestSignedUpload: (payload: {
    folder_path: string;
    resource_type?: string;
    public_id?: string;
  }) =>
    apiRequest<SignedUploadParams>("/admin/media/assets/signed-upload/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  registerAsset: (payload: Record<string, unknown>) =>
    apiRequest<MediaAsset>("/admin/media/assets/register/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  mapVariantMedia: (payload: {
    variant: number;
    media_asset: number;
    media_role?: string;
    position?: number;
    is_primary?: boolean;
  }) =>
    apiRequest("/admin/media/variants/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getReports: () => apiRequest<MediaReportSummary>("/admin/media/reports/"),
};
