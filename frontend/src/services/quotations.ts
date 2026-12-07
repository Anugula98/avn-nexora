import { apiRequest } from "./api";

export interface QuoteStatusHistoryDto {
  id: number;
  from_status: string;
  to_status: string;
  actor_email: string;
  reason: string;
  created_at: string;
}

export interface QuoteRequestDto {
  id: string;
  quote_number: string;
  customer_email: string;
  configuration_id: string;
  model_file_id: string;
  status:
    | "submitted"
    | "under_review"
    | "quoted"
    | "revision_requested"
    | "accepted"
    | "expired"
    | "rejected"
    | "paid";
  pricing_version: number;
  auto_estimate_snapshot: {
    estimate?: {
      estimated_grams?: string;
      estimated_hours?: string;
      estimate_label?: string;
    };
    breakdown?: {
      subtotal_inr?: string;
      gst_amount_inr?: string;
      total_inr?: string;
    };
  };
  final_subtotal_inr: string | null;
  gst_rate_percent: string;
  gst_amount_inr: string | null;
  shipping_inr: string;
  final_total_inr: string | null;
  staff_notes: string;
  customer_notes: string;
  expires_at: string | null;
  order_id: number | null;
  status_history: QuoteStatusHistoryDto[];
  created_at: string;
  updated_at: string;
}

export interface QuoteCheckoutResponse {
  quote_id: string;
  quote_number: string;
  order_id: number;
  order_number: string;
  payment: {
    provider: string;
    provider_order_id: string;
    amount_inr: string;
    amount_paise: number;
    currency: string;
    checkout_key?: string;
    status?: string;
  };
}

export async function submitQuoteRequest(
  configurationId: string,
  customerNotes = ""
): Promise<QuoteRequestDto> {
  return apiRequest<QuoteRequestDto>("/quotations/", {
    method: "POST",
    body: JSON.stringify({
      configuration_id: configurationId,
      customer_notes: customerNotes,
    }),
  });
}

export async function listCustomerQuotes(): Promise<QuoteRequestDto[]> {
  return apiRequest<QuoteRequestDto[]>("/quotations/");
}

export async function getCustomerQuote(quoteId: string): Promise<QuoteRequestDto> {
  return apiRequest<QuoteRequestDto>(`/quotations/${quoteId}/`);
}

export async function acceptQuote(quoteId: string): Promise<QuoteRequestDto> {
  return apiRequest<QuoteRequestDto>(`/quotations/${quoteId}/accept/`, {
    method: "POST",
  });
}

export async function requestQuoteRevision(
  quoteId: string,
  customerNotes: string
): Promise<QuoteRequestDto> {
  return apiRequest<QuoteRequestDto>(`/quotations/${quoteId}/request-revision/`, {
    method: "POST",
    body: JSON.stringify({ customer_notes: customerNotes }),
  });
}

export async function checkoutQuote(
  quoteId: string,
  address: {
    recipient_name: string;
    phone: string;
    line1: string;
    line2?: string;
    city: string;
    state: string;
    pin_code: string;
  }
): Promise<QuoteCheckoutResponse> {
  return apiRequest<QuoteCheckoutResponse>(`/quotations/${quoteId}/checkout/`, {
    method: "POST",
    body: JSON.stringify(address),
  });
}

export async function verifyQuotePayment(payload: {
  provider_order_id: string;
  provider_payment_id: string;
  signature: string;
}): Promise<{ status: string }> {
  return apiRequest<{ status: string }>("/payments/verify/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listAdminQuotes(statusFilter = ""): Promise<QuoteRequestDto[]> {
  const query = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
  return apiRequest<QuoteRequestDto[]>(`/quotations/admin/${query}`);
}

export async function sendAdminQuote(
  quoteId: string,
  payload: {
    final_subtotal_inr: string;
    shipping_inr: string;
    staff_notes: string;
    expiry_hours?: number;
  }
): Promise<QuoteRequestDto> {
  return apiRequest<QuoteRequestDto>(`/quotations/admin/${quoteId}/quote/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function rejectAdminQuote(
  quoteId: string,
  reason: string
): Promise<QuoteRequestDto> {
  return apiRequest<QuoteRequestDto>(`/quotations/admin/${quoteId}/reject/`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}
