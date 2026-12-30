import { setOrderingPaused } from "@/lib/ordering";
import { formatPrice, gstSuffix, priceWithGst, sumWithGst } from "@/lib/price";
import { apiRequest, apiUrl } from "./api";

export interface Brand {
  id: number;
  name: string;
  slug: string;
  description: string;
  is_active: boolean;
}

export interface Category {
  id: number;
  name: string;
  slug: string;
  parent: number | null;
  parent_slug: string;
  description: string;
  meta_title: string;
  meta_description: string;
  is_active: boolean;
}

export interface ProductVariant {
  id: number;
  sku: string;
  title: string;
  price_inr: string;
  mrp_inr?: string | null;
  /** The lowest price in the 30 days before the present one; null when it never changed. */
  prior_price_inr?: string | null;
  gst_rate: string;
  hsn_code: string;
  colour: string;
  colour_hex: string;
  material: string;
  /** Packed weight and size, only when they differ from the product's. */
  weight_grams?: number | null;
  dimensions_cm?: string;
  is_active: boolean;
  stock_status: "in_stock" | "out_of_stock";
  low_stock_count: number | null;
  resolved_attributes?: ProductAttribute[];
}

export interface ProductMedia {
  id: number;
  variant_id?: number | null;
  image_url: string;
  thumb_url: string;
  medium_url: string;
  alt_text: string;
  is_primary: boolean;
  /** A drawing or 3D render, not a photo. */
  is_illustration?: boolean;
  role?: string;
}

export interface ProductAttribute {
  code: string;
  name: string;
  unit: string;
  value: string;
  data_type?: string;
  group_code?: string;
  group_name?: string;
  source?: string;
  is_variant_attribute?: boolean;
  /** The ends of the bar that shows the value. */
  scale_min?: number | null;
  scale_max?: number | null;
}

export interface SpecificationGroup {
  code: string;
  name: string;
  position: number;
  attributes: ProductAttribute[];
}

export interface CompatibilityItem {
  target_id: number;
  target_name: string;
  target_slug: string;
  notes: string;
}

export interface Product {
  id: number;
  name: string;
  slug: string;
  product_type: string;
  brand_name: string;
  brand_slug: string;
  category_name: string;
  category_slug: string;
  short_description: string;
  description_heading?: string;
  description?: string;
  key_facts?: { icon: string; title: string; note: string }[];
  printer_fit?: { kind: "works" | "warning"; title: string; note: string }[];
  image_url?: string;
  thumbnail_url?: string;
  datasheet_url?: string;
  user_manual_url?: string;
  video_url?: string;
  model_3d_url?: string;
  highlights?: string[];
  /** Plain text or simple HTML, as staff typed it. Show it with featureLines(). */
  key_features?: string;
  warranty_months?: number;
  lead_time_days?: number;
  /** Printed after the order, so it never sells out. */
  made_to_order?: boolean;
  /** Asked before the product goes into the cart, such as "Name on the bookmark". Empty: no text box. */
  personal_text_label?: string;
  personal_text_max?: number;
  min_order_quantity?: number;
  weight_grams?: number | null;
  /** Delivery for one item of the lightest variant; null when the courier prices only at checkout. */
  delivery_from_inr?: string | null;
  dimensions_cm?: string;
  country_of_origin?: string;
  /** Name and address. */
  manufacturer?: string;
  /** Name and address, when that is not the manufacturer. */
  packer_importer?: string;
  is_featured?: boolean;
  meta_title?: string;
  meta_description?: string;
  is_demo: boolean;
  is_bundle: boolean;
  bundle_discount_percent: string;
  variants: ProductVariant[];
  media: ProductMedia[];
  attributes?: ProductAttribute[];
  grouped_specifications?: SpecificationGroup[];
  compatible_with?: CompatibilityItem[];
}

export interface PaginatedProducts {
  count: number;
  next: string | null;
  previous: string | null;
  results: Product[];
}

export interface CompareResult {
  product_type: string;
  products: {
    id: number;
    name: string;
    slug: string;
    brand: string;
    min_price_inr: string;
    gst_rate: string;
    image_url: string;
  }[];
  attribute_rows: {
    code: string;
    name: string;
    unit: string;
    group_name?: string;
    values: string[];
  }[];
}

export interface CartItem {
  /** A personalised product has one line per text, so `variant_id` does not name a line. */
  line_id: number;
  variant_id: number;
  sku: string;
  title: string;
  product_name: string;
  product_slug: string;
  quantity: number;
  unit_price_inr: string;
  gst_rate: string;
  line_total_inr: string;
  stock_status: string;
  product_type?: string;
  /** Empty without a picture: a filament then shows a spool in `colour_hex`. */
  image_url?: string;
  colour_hex?: string;
  personal_text_label?: string;
  personal_text?: string;
}

export interface CartSummary {
  cart_id: number;
  items: CartItem[];
  subtotal_inr: string;
  warnings: string[];
  /** Delivery for the cart's weight with our courier; null when it is priced only at checkout. */
  delivery_from_inr?: string | null;
  /** Delivery is free from this subtotal on, with GST; null when it never is. */
  free_delivery_from_inr?: string | null;
}

/** How many rupees are missing for free delivery: 0 when it is free, null when the shop never sends for free. */
export function missingForFreeDelivery(cart: CartSummary): number | null {
  const from = Number(cart.free_delivery_from_inr);
  return from > 0 ? Math.max(0, Math.round((from - sumWithGst(cart.items)) * 100) / 100) : null;
}

/** "Delivery ₹229, confirmed at checkout" for a cart, or the plain checkout note without a price. */
export function cartDeliveryNote(cart: CartSummary): string {
  if (missingForFreeDelivery(cart) === 0) return "Delivery is free.";
  if (cart.delivery_from_inr) {
    const rate = Math.max(0, ...cart.items.map((item) => Number(item.gst_rate))); // delivery has the rate of the goods
    return `Delivery about ${formatPrice(priceWithGst(cart.delivery_from_inr, rate))}${gstSuffix(rate)} for this weight, confirmed at checkout.`;
  }
  return "Shipping is added at checkout.";
}

export interface CartBadges {
  authenticated?: boolean;
  cart_count: number;
  wishlist_count: number;
  ordering_paused?: boolean;
}

export interface WishlistItem {
  variant_id: number;
  sku: string;
  title: string;
  product_name: string;
  product_slug: string;
  price_inr: string;
  gst_rate: string;
  stock_status: string;
  product_type: string;
  /** Empty when the product has no picture. */
  image_url: string;
}

export function getServerApiBase(): string {
  if (typeof window === "undefined") {
    return (
      process.env.INTERNAL_API_URL?.replace(/\/$/, "") ||
      process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
      "http://localhost:8000/api/v1"
    );
  }
  return process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost/api/v1";
}

/** How long a product page is reused; `useLiveStock` keeps price and stock current meanwhile. */
export const PRODUCT_PAGE_CACHE: RequestInit = { next: { revalidate: 60 } };

export async function fetchProducts(
  params: Record<string, string | undefined> = {},
  init: RequestInit = { cache: "no-store" }
): Promise<PaginatedProducts> {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v) qs.set(k, v);
  }
  const base = getServerApiBase();
  const res = await fetch(apiUrl(base, `/catalog/products/?${qs.toString()}`), init);
  // Not "no products": the shop would look empty while the API is down.
  if (!res.ok) throw new Error(`Product list request failed (${res.status})`);
  return res.json() as Promise<PaginatedProducts>;
}

export async function fetchProductBySlug(
  slug: string,
  init: RequestInit = { cache: "no-store" }
): Promise<Product | null> {
  const base = getServerApiBase();
  const url = apiUrl(base, `/catalog/products/${encodeURIComponent(slug)}/`);
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      const res = await fetch(url, init);
      if (res.status === 404) return null;
      if (res.ok) return res.json() as Promise<Product>;
      if (res.status < 500 || attempt === 1) {
        throw new Error(`Product request failed (${res.status})`);
      }
    } catch (err) {
      if (attempt === 1) throw err;
    }
    await new Promise((resolve) => setTimeout(resolve, 1500));
  }
  throw new Error("Product request failed");
}

export async function fetchCategories(): Promise<Category[]> {
  const base = getServerApiBase();
  const res = await fetch(apiUrl(base, "/catalog/categories/"), { cache: "no-store" });
  if (!res.ok) return [];
  return res.json() as Promise<Category[]>;
}

export async function fetchBrands(): Promise<Brand[]> {
  const base = getServerApiBase();
  const res = await fetch(apiUrl(base, "/catalog/brands/"), { cache: "no-store" });
  if (!res.ok) return [];
  return res.json() as Promise<Brand[]>;
}

export interface AttributeFilterFacet {
  code: string;
  name: string;
  unit: string;
  data_type?: string;
  min?: number;
  max?: number;
  options: string[];
  option_items?: { code: string; label: string; value: string; colour_hex: string }[];
}

export interface ProductFacets {
  product_types?: { value: string; label: string }[];
  attribute_filters?: AttributeFilterFacet[];
  [key: string]: string[] | { value: string; label: string }[] | AttributeFilterFacet[] | undefined;
}

export async function fetchProductFacets(type: string, category?: string): Promise<ProductFacets> {
  const query = new URLSearchParams({ product_type: type });
  if (category) query.set("category", category);
  const response = await fetch(apiUrl(getServerApiBase(), `/catalog/facets/?${query}`), { next: { revalidate: 60 } });
  return response.ok ? (response.json() as Promise<ProductFacets>) : {};
}

export async function fetchSuggestions(
  q: string, signal?: AbortSignal
): Promise<{ name: string; slug: string; product_type: string }[]> {
  if (!q.trim()) return [];
  return apiRequest(`/catalog/search/suggestions/?q=${encodeURIComponent(q)}`, {
    method: "GET",
    signal,
  });
}

export function fetchStoreSearchSuggestions(q: string, signal: AbortSignal) {
  return apiRequest<{
    products: { name: string; slug: string; product_type: string }[];
    categories: { name: string; slug: string }[];
  }>(`/catalog/search/suggestions/?include_categories=1&q=${encodeURIComponent(q)}`, { signal });
}

export interface CompatibleProductItem {
  id: number;
  name: string;
  slug: string;
  product_type: string;
  brand_name: string;
  image_url: string;
  min_price_inr: string;
  gst_rate: string;
  default_variant_id: number | null;
  colour_hex?: string;
  relationship: string;
  compatibility_status: "compatible" | "potential_compatible" | "incompatible" | "unknown";
  is_verified: boolean;
  basis: string;
  verification_source: string;
  notes: string;
}

export interface ProductCompatibilityBundle {
  product_slug: string;
  verified_compatible: CompatibleProductItem[];
  materials: CompatibleProductItem[];
  accessories: CompatibleProductItem[];
  spare_parts: CompatibleProductItem[];
  rule_candidates: CompatibleProductItem[];
  incompatible: CompatibleProductItem[];
}

export interface CompatibilityCheckResult {
  source_product: string;
  target_product: string;
  source_sku: string | null;
  target_sku: string | null;
  status: "compatible" | "potential_compatible" | "incompatible" | "unknown";
  basis: string;
  relationship: string | null;
  is_verified: boolean;
  verification_source?: string;
  rule_code?: string;
  notes?: string;
}

export async function fetchProductCompatibilityBundle(
  slug: string,
  init: RequestInit = { cache: "no-store" }
): Promise<ProductCompatibilityBundle | null> {
  const res = await fetch(
    apiUrl(getServerApiBase(), `/catalog/products/${encodeURIComponent(slug)}/compatible/`),
    init
  );
  if (!res.ok) return null;
  return res.json() as Promise<ProductCompatibilityBundle>;
}

export async function checkCompatibilityApi(params: {
  source_product?: string;
  target_product?: string;
  source_sku?: string;
  target_sku?: string;
}): Promise<CompatibilityCheckResult> {
  const query = new URLSearchParams();
  if (params.source_product) query.set("source_product", params.source_product);
  if (params.target_product) query.set("target_product", params.target_product);
  if (params.source_sku) query.set("source_sku", params.source_sku);
  if (params.target_sku) query.set("target_sku", params.target_sku);
  return apiRequest(`/catalog/compatibility/check/?${query.toString()}`, { method: "GET" });
}

export async function compareProductsApi(ids: number[]): Promise<CompareResult> {
  return apiRequest(`/catalog/compare/?ids=${ids.join(",")}`, { method: "GET" });
}

export async function getCart(): Promise<CartSummary> {
  return apiRequest("/cart/", { method: "GET" });
}

/** The server's limit for one product in an order. */
export const MAX_QUANTITY = 10;

export const CART_CHANGED = "avn-cart-changed";

export async function getCartBadges(signal?: AbortSignal) {
  const badges = await apiRequest<CartBadges>(
    "/cart/badges/",
    { signal },
  );
  setOrderingPaused(badges.ordering_paused === true);
  return badges;
}

function announceCartChange() {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(CART_CHANGED));
}

/**
 * Puts more pieces in the cart, on top of what is there. `personal_text` only for a personalised
 * product: each text gets its own line. Buy now passes `add` false: it orders exactly `quantity`.
 */
export async function addToCart(variant_id: number, quantity = 1, personal_text?: string, add = true): Promise<CartSummary> {
  const cart = await apiRequest<CartSummary>("/cart/items/", {
    method: "POST",
    body: JSON.stringify({ variant_id, quantity, personal_text, add }),
  });
  announceCartChange();
  return cart;
}

/** Sets how many pieces one line of the cart has. */
export async function setCartQuantity(line: CartItem, quantity: number): Promise<CartSummary> {
  const cart = await apiRequest<CartSummary>("/cart/items/", {
    method: "POST",
    body: JSON.stringify({ variant_id: line.variant_id, line_id: line.line_id, quantity }),
  });
  announceCartChange();
  return cart;
}

export async function removeFromCart(line: CartItem): Promise<CartSummary> {
  const cart = await apiRequest<CartSummary>(`/cart/items/${line.variant_id}/?line=${line.line_id}`, { method: "DELETE" });
  announceCartChange();
  return cart;
}

export async function saveCartItemForLater(line: CartItem): Promise<CartSummary> {
  const cart = await apiRequest<CartSummary>(`/cart/items/${line.variant_id}/save/?line=${line.line_id}`, { method: "POST" });
  announceCartChange();
  return cart;
}

export async function getWishlist(): Promise<WishlistItem[]> {
  return apiRequest("/wishlist/", { method: "GET" });
}

export async function addToWishlist(variant_id: number): Promise<WishlistItem[]> {
  const wishlist = await apiRequest<WishlistItem[]>("/wishlist/", {
    method: "POST",
    body: JSON.stringify({ variant_id }),
  });
  announceCartChange();
  return wishlist;
}

export async function removeFromWishlist(variant_id: number): Promise<void> {
  await apiRequest(`/wishlist/${variant_id}/`, { method: "DELETE" });
  announceCartChange();
}

export async function adminImportCsv(csvText: string): Promise<{
  imported: number;
  errors: { row: number; error: string }[];
}> {
  return apiRequest("/admin/catalog/products/import-csv/", {
    method: "POST",
    body: JSON.stringify({ csv: csvText }),
  });
}

export async function adminListStock(): Promise<
  {
    id: number;
    variant_id: number;
    warehouse: number;
    warehouse_code: string;
    quantity_on_hand: number;
    quantity_reserved: number;
    available_quantity: number;
    reorder_threshold: number;
  }[]
> {
  return apiRequest("/admin/inventory/stock/", { method: "GET" });
}

export async function adminAdjustStock(payload: {
  variant_id: number;
  warehouse_id: number;
  quantity_delta: number;
  reason?: string;
}): Promise<"changed" | "waiting"> {
  // A large change comes back as a pending adjustment: a second person has to approve it.
  const change = await apiRequest<{ status?: string }>("/admin/inventory/stock/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return change.status === "pending" ? "waiting" : "changed";
}

/** Asks for one email when a sold-out variant is back in stock. */
export async function requestStockAlert(variantId: number, email: string): Promise<void> {
  await apiRequest("/catalog/stock-alerts/", {
    method: "POST",
    body: JSON.stringify({ variant_id: variantId, email }),
  });
}
