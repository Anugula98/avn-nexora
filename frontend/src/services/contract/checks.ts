import type { Address, UserProfile } from "../auth";
import type { CheckoutPayment } from "@/components/storefront/PaymentCheckout";
import type { OrderLine } from "@/components/storefront/ReturnRequestForm";
import type {
  Brand, CartBadges, CartItem, CartSummary, Category, PaginatedProducts, Product, ProductMedia, ProductVariant,
  WishlistItem,
} from "../catalog";
import type {
  GoodsReceipt, InventoryAdjustment, InventoryLevel, InventoryMovement, InventoryTransfer,
  PurchaseOrder, ReorderRule, StockPolicy, Supplier, Warehouse, WarehouseLocation,
} from "../inventory";
import type { PrinterDto, PrintJobDto, SpoolDto } from "../manufacturing";
import type { MediaAsset } from "../media";
import type { PersonalisedOrderDto, PersonalisedProductTypeDto } from "../personalised";
import type { ModelConfigurationDto, ModelFileDto, PrinterProfileDto } from "../printing";
import type { QuoteCheckoutResponse, QuoteRequestDto, QuoteStatusHistoryDto } from "../quotations";
import type { MyReview, QuestionList, ReviewList } from "../reviews";
import type {
  AdminOrder, ConfirmedCheckout, CouponItem, CustomerInvoice, CustomerOrder, CustomerOrderDetail, CustomerReturn,
  GSTSummary, HelpArticle, OrgSummary, PaymentMismatch, PublicSeller, SupportTicket, TrackingResult,
} from "../responses";
import type { Agrees, Expect, ResponseOf, RowOf, Schema } from "./agreement";

export type Checks = [
  Expect<Agrees<UserProfile, Schema["User"]>>,
  Expect<Agrees<Address, Schema["Address"]>>,
  Expect<Agrees<Brand, Schema["Brand"]>>,
  Expect<Agrees<Category, Schema["Category"]>>,
  Expect<Agrees<ProductVariant, Schema["ProductVariant"]>>,
  Expect<Agrees<ProductMedia, Schema["ProductMedia"]>>,
  Expect<Agrees<Product, Schema["ProductDetail"]>>,
  Expect<Agrees<PaginatedProducts, Schema["PaginatedProductListList"]>>,
  Expect<Agrees<Warehouse, Schema["Warehouse"]>>,
  Expect<Agrees<WarehouseLocation, Schema["WarehouseLocation"]>>,
  Expect<Agrees<StockPolicy, Schema["StockPolicy"]>>,
  Expect<Agrees<InventoryLevel, Schema["InventoryLevel"]>>,
  Expect<Agrees<InventoryMovement, Schema["InventoryMovement"]>>,
  Expect<Agrees<InventoryAdjustment, Schema["InventoryAdjustment"]>>,
  Expect<Agrees<InventoryTransfer, Schema["InventoryTransfer"]>>,
  Expect<Agrees<Supplier, Schema["Supplier"]>>,
  Expect<Agrees<PurchaseOrder, Schema["PurchaseOrder"]>>,
  Expect<Agrees<GoodsReceipt, Schema["GoodsReceipt"]>>,
  Expect<Agrees<ReorderRule, Schema["ReorderRule"]>>,
  Expect<Agrees<PrinterDto, Schema["Printer"]>>,
  Expect<Agrees<SpoolDto, Schema["Spool"]>>,
  Expect<Agrees<PrintJobDto, Schema["PrintJob"]>>,
  Expect<Agrees<MediaAsset, Schema["MediaAsset"]>>,
  Expect<Agrees<PersonalisedProductTypeDto, Schema["PersonalisedProductType"]>>,
  Expect<Agrees<PersonalisedOrderDto, Schema["PersonalisedOrder"]>>,
  Expect<Agrees<ModelFileDto, Schema["ModelFile"]>>,
  Expect<Agrees<PrinterProfileDto, Schema["PrinterProfile"]>>,
  Expect<Agrees<ModelConfigurationDto, Schema["ModelConfiguration"]>>,
  Expect<Agrees<QuoteStatusHistoryDto, Schema["QuoteStatusHistory"]>>,
  Expect<Agrees<QuoteRequestDto, Schema["QuoteRequest"]>>,
  Expect<Agrees<ReviewList, ResponseOf<"/api/v1/catalog/products/{slug}/reviews/">>>,
  Expect<Agrees<MyReview, ResponseOf<"/api/v1/catalog/products/{slug}/reviews/mine/">>>,
  Expect<Agrees<QuestionList, ResponseOf<"/api/v1/catalog/products/{slug}/questions/">>>,
  // Cart and checkout
  Expect<Agrees<CartSummary, ResponseOf<"/api/v1/cart/">>>,
  Expect<Agrees<CartSummary, ResponseOf<"/api/v1/cart/items/", "post">>>,
  Expect<Agrees<CartSummary, ResponseOf<"/api/v1/cart/items/{variant_id}/", "delete">>>,
  Expect<Agrees<CartSummary, ResponseOf<"/api/v1/cart/items/{variant_id}/save/", "post">>>,
  Expect<Agrees<CartItem, Schema["CartItem"]>>,
  Expect<Agrees<CartBadges, ResponseOf<"/api/v1/cart/badges/">>>,
  Expect<Agrees<WishlistItem, RowOf<"/api/v1/wishlist/">>>,
  Expect<Agrees<WishlistItem, RowOf<"/api/v1/wishlist/", "post">>>,
  Expect<Agrees<ConfirmedCheckout, ResponseOf<"/api/v1/checkout/sessions/{session_token}/confirm/", "post">>>,
  Expect<Agrees<CheckoutPayment, Schema["CheckoutPayment"]>>,
  Expect<Agrees<{ status: string }, ResponseOf<"/api/v1/payments/verify/", "post">>>,
  Expect<Agrees<QuoteCheckoutResponse, ResponseOf<"/api/v1/quotations/{quote_id}/checkout/", "post">>>,
  // Orders, invoices and returns
  Expect<Agrees<CustomerOrder, RowOf<"/api/v1/orders/">>>,
  Expect<Agrees<CustomerOrderDetail, ResponseOf<"/api/v1/orders/{order_number}/">>>,
  Expect<Agrees<OrderLine, Schema["OrderLine"]>>,
  Expect<Agrees<PublicSeller, Schema["PublicSeller"]>>,
  Expect<Agrees<AdminOrder, RowOf<"/api/v1/admin/orders/">>>,
  Expect<Agrees<TrackingResult, ResponseOf<"/api/v1/orders/{order_number}/tracking/", "post">>>,
  Expect<Agrees<CustomerInvoice, RowOf<"/api/v1/invoices/">>>,
  Expect<Agrees<{ download_url: string }, ResponseOf<"/api/v1/invoices/{invoice_id}/download-link/">>>,
  Expect<Agrees<CustomerReturn, RowOf<"/api/v1/returns/">>>,
  Expect<Agrees<{ id: number }, ResponseOf<"/api/v1/returns/", "post">>>,
  // Finance, marketing, support and B2B
  Expect<Agrees<GSTSummary, ResponseOf<"/api/v1/admin/invoices/gst-summary/">>>,
  Expect<Agrees<PaymentMismatch, RowOf<"/api/v1/admin/payments/reconciliation/">>>,
  Expect<Agrees<CouponItem, RowOf<"/api/v1/admin/promotions/coupons/">>>,
  Expect<Agrees<HelpArticle, RowOf<"/api/v1/support/kb/">>>,
  Expect<Agrees<HelpArticle, RowOf<"/api/v1/support/kb/suggest/">>>,
  Expect<Agrees<SupportTicket, RowOf<"/api/v1/support/tickets/">>>,
  Expect<Agrees<SupportTicket, ResponseOf<"/api/v1/support/tickets/", "post">>>,
  Expect<Agrees<OrgSummary, ResponseOf<"/api/v1/b2b/organisations/me/">>>,
];
