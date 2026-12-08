import { apiRequest } from "./api";
import type { GSTEstimateResult } from "./tax";

export interface ResolvedSKUPrice {
  sku: string;
  quantity: number;
  currency: string;
  source: string;
  price_list_code: string;
  customer_group: string;
  unit_price: string;
  mrp: string | null;
  discount_vs_mrp_percent: string;
  line_gross: string;
  price_includes_tax: boolean;
  applied_tier: {
    minimum_quantity: number;
    maximum_quantity: number | null;
    pricing_method: string;
  } | null;
  applied_rules: string[];
  tax_resolved: boolean;
  gst_breakdown: GSTEstimateResult | null;
}

export function resolveSkuPriceApi(params: {
  sku: string;
  quantity?: number;
  customer_group?: string;
  buyer_state?: string;
}): Promise<ResolvedSKUPrice> {
  const query = new URLSearchParams({ sku: params.sku });
  if (params.quantity) query.set("quantity", String(params.quantity));
  if (params.customer_group) query.set("customer_group", params.customer_group);
  if (params.buyer_state) query.set("buyer_state", params.buyer_state);
  return apiRequest(`/pricing/resolve/?${query.toString()}`, { method: "GET" });
}
