/** Response shapes the pages rely on. contract/checks.ts compares each with the API schema. */
import type { CheckoutPayment } from "@/components/storefront/PaymentCheckout";
import type { OrderLine } from "@/components/storefront/ReturnRequestForm";

/** The business that sold the goods, as shown to customers. */
export interface PublicSeller {
  /** Empty unless staff chose to show it on order and invoice pages. */
  legal_name: string;
  trade_name?: string;
  gstin?: string;
  state_name?: string;
  address?: string;
}

/** The last three are as the product is now, and empty for a custom print. */
export interface CustomerOrderLine extends OrderLine {
  /** Before GST. */
  line_total_inr: string;
  gst_rate: string;
  /** Empty when the product is no longer in the shop. */
  product_slug: string;
  product_type: string;
  image_url: string;
}

export interface CustomerOrder {
  id: number;
  order_number: string;
  status: string;
  discount_inr: string;
  tax_inr: string;
  shipping_inr: string;
  total_inr: string;
  estimated_days?: number | null;
  expected_delivery_date?: string | null;
  created_at: string;
  seller: PublicSeller;
  lines: CustomerOrderLine[];
  /** Null for an order that staff made without one. */
  shipping_address: OrderAddress | null;
  status_history: { to_status: string; created_at: string }[];
}

/** One order, read by its number. A list of orders comes without the refunds. */
export interface CustomerOrderDetail extends CustomerOrder {
  /** Oldest first. A failed refund is left out. */
  refunds: { amount_inr: string; status: "pending" | "processed"; created_at: string }[];
  /** It waits for a payment by the customer. False for a company order, paid by bank transfer. */
  can_pay_online: boolean;
  /** Until the order is packed, and not for a company order. */
  can_change_address: boolean;
  customer_email: string;
  /** Opens the order without an account. */
  lookup_token: string;
}

export interface OrderAddress {
  recipient_name: string;
  phone: string;
  line1: string;
  line2?: string;
  city: string;
  state: string;
  pin_code: string;
}

export interface AdminOrder {
  id: number;
  order_number: string;
  customer_email: string;
  status: string;
  subtotal_inr: string;
  discount_inr: string;
  tax_inr: string;
  shipping_inr: string;
  total_inr: string;
  estimated_days?: number | null;
  expected_delivery_date?: string | null;
  created_at: string;
  lines: CustomerOrderLine[];
  shipping_address: OrderAddress | null;
  status_history: { from_status: string; to_status: string; reason: string; created_at: string }[];
}

export interface CustomerInvoice {
  id: number;
  invoice_number: string;
  order_number: string;
  issued_at: string;
  total_inr: string;
  seller: PublicSeller;
}

export interface CustomerReturn {
  id: number;
  order_id: number;
  order_number: string;
  created_at: string;
  status: string;
  return_awb: string;
  refund_amount_inr: string;
}

export interface ConfirmedCheckout {
  order: CustomerOrder & { customer_email: string; subtotal_inr: string; lookup_token?: string };
  payment: CheckoutPayment;
}

export interface DeliveryEstimate {
  pin_code: string;
  serviceable: boolean;
  reason: string;
  estimated_days: number | null;
  expected_delivery_date: string | null;
  shipping_inr: string | null;
  carrier: string;
}

export interface TrackingResult {
  order_number: string;
  order_status: string;
  estimated_days?: number | null;
  expected_delivery_date?: string | null;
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
  topic_name?: string;
  topic_icon?: string;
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
