import { ApiError, apiRequest, resolvePublicBackendUrl } from "./api";

export interface PersonalisedProductTypeDto {
  id: number;
  code: string;
  name: string;
  description: string;
  option_schema: Array<{ key: string; label: string; required: boolean }>;
}

export interface PersonalisedOrderDto {
  id: string;
  order_number: string;
  product_type_code: string;
  product_type_name: string;
  custom_text: string;
  option_values: Record<string, string>;
  status: "submitted" | "preview_uploaded" | "revision_requested" | "approved" | "in_production";
  approved_at: string | null;
  assets: Array<{
    id: string;
    role: string;
    original_name: string;
    mime_type: string;
    size_bytes: number;
  }>;
  revisions: Array<{
    id: number;
    revision_number: number;
    action: string;
    notes: string;
    created_at: string;
  }>;
}

export async function listPersonalisedTypes(): Promise<PersonalisedProductTypeDto[]> {
  return apiRequest<PersonalisedProductTypeDto[]>("/printing/personalised/types/");
}

export async function listPersonalisedOrders(signal?: AbortSignal): Promise<PersonalisedOrderDto[]> {
  return apiRequest<PersonalisedOrderDto[]>("/printing/personalised/orders/", { signal });
}

export async function createPersonalisedOrder(payload: {
  product_type_code: string;
  custom_text: string;
  option_values: Record<string, string>;
}): Promise<PersonalisedOrderDto> {
  return apiRequest<PersonalisedOrderDto>("/printing/personalised/orders/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function approvePersonalisedDesign(
  orderId: string,
  notes = ""
): Promise<PersonalisedOrderDto> {
  return apiRequest<PersonalisedOrderDto>(
    `/printing/personalised/orders/${orderId}/approve/`,
    {
      method: "POST",
      body: JSON.stringify({ notes }),
    }
  );
}

export async function requestPersonalisedRevision(
  orderId: string,
  notes: string
): Promise<PersonalisedOrderDto> {
  return apiRequest<PersonalisedOrderDto>(
    `/printing/personalised/orders/${orderId}/request-revision/`,
    {
      method: "POST",
      body: JSON.stringify({ notes }),
    }
  );
}

const MAX_REFERENCE_BYTES = 10 * 1024 * 1024; // as MAX_PERSONALISED_IMAGE_BYTES in the backend

export async function uploadPersonalisedReference(orderId: string, file: File, role: string) {
  // Checked here too: the shop's server cannot pass on a much larger body, so the API never sees it.
  if (file.size > MAX_REFERENCE_BYTES) throw new ApiError("Image must be at most 10 MB.", 0);
  const payload = new FormData();
  payload.set("file", file);
  payload.set("role", role);
  return apiRequest<PersonalisedOrderDto["assets"][number]>(
    `/printing/personalised/orders/${orderId}/assets/`, { method: "POST", body: payload },
  );
}

export async function getPersonalisedAssetLink(assetId: string) {
  const asset = await apiRequest<{ download_url: string }>(`/printing/personalised/assets/${assetId}/download-url/`);
  return resolvePublicBackendUrl(asset.download_url);
}
