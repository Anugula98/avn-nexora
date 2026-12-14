/** Response shapes the pages rely on. contract/checks.ts compares each with the API schema. */
import type { CheckoutPayment } from "@/components/storefront/PaymentCheckout";
import type { OrderLine } from "@/components/storefront/ReturnRequestForm";

/** The business that sold the goods, as shown to customers. */
export interface PublicSeller {
  legal_name: string;
  trade_name?: string;
  gstin?: string;
  state_name?: string;
  address?: string;
}

export interface CustomerOrder {
  id: number;
  order_number: string;
  status: string;
  total_inr: string;
  created_at: string;
  seller: PublicSeller;
  lines: OrderLine[];
}

export interface AdminOrder {
  id: number;
  order_number: string;
  customer_email: string;
  status: string;
  total_inr: string;
}

export interface CustomerInvoice {
  id: number;
  invoice_number: string;
  issued_at: string;
  total_inr: string;
  seller: PublicSeller;
}

export interface CustomerReturn {
  id: number;
  order_id: number;
  status: string;
  return_awb: string;
  refund_amount_inr: string;
}

export interface ConfirmedCheckout {
  order: { order_number: string; total_inr: string; status: string; lookup_token?: string };
  payment: CheckoutPayment;
}

export interface TrackingResult {
  order_number: string;
  order_status: string;
  shipment: null | {
    /** Null until the courier has accepted the shipment. */
    awb_number: string | null;
    courier: string;
    status: string;
    events: { courier_status: string; location: string; description: string; occurred_at: string }[];
  };
}

export interface GSTSummary {
  financial_year: string;
  net_total_inr: string;
  net_cgst_inr: string;
  net_sgst_inr: string;
  net_igst_inr: string;
  invoice_count: string;
  credit_note_count: string;
}

export interface PaymentMismatch {
  id: number;
  provider_payment_id: string;
  local_status: string;
  provider_status: string;
}

export interface HelpArticle {
  id: string;
  title: string;
  category: string;
  summary: string;
  body: string;
}

export interface SupportTicket {
  id: string;
  ticket_number: string;
  subject: string;
  category: string;
  status: string;
  // The schema allows "internal", but the customer API already leaves those staff notes out.
  messages?: { id: number; direction: "inbound" | "outbound" | "internal"; body: string; created_at: string }[];
}

export interface OrgSummary {
  organisation: {
    id: string;
    legal_name: string;
    gstin: string;
    status: string;
  } | null;
  membership: {
    role: string;
    spending_limit_inr: string | null;
  } | null;
}

export interface CouponItem {
  id: number;
  code: string;
  discount_type: string;
  value: string;
  min_cart_value_inr: string;
  times_redeemed: number;
  total_limit: number | null;
  is_active: boolean;
}
