import { apiRequest } from "./api";

export interface GSTEstimateResult {
  supply_type: "intra_state" | "inter_state";
  tax_treatment: string;
  price_includes_tax: boolean;
  gst_rate: string;
  cess_rate: string;
  taxable_amount_inr: string;
  cgst_inr: string;
  sgst_inr: string;
  utgst_inr: string;
  igst_inr: string;
  cess_inr: string;
  total_tax_inr: string;
  final_total_inr: string;
}

export interface GSTINValidationResult {
  gstin: string;
  valid_format: boolean;
  registration_verified: boolean;
  state_code?: string;
  state_name?: string;
  jurisdiction_type?: string;
  error?: string;
}

export function estimateTaxApi(payload: {
  amount_inr: string;
  gst_rate?: string;
  price_includes_tax?: boolean;
  seller_state?: string;
  buyer_state?: string;
  product_slug?: string;
  sku?: string;
}): Promise<GSTEstimateResult> {
  return apiRequest("/tax/estimate/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function validateGstinApi(gstin: string): Promise<GSTINValidationResult> {
  return apiRequest("/tax/validate-gstin/", {
    method: "POST",
    body: JSON.stringify({ gstin }),
  });
}
