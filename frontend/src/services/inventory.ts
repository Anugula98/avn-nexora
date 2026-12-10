import { apiRequest } from "@/services/api";

export interface PublicStockAvailability {
  variant_id: number;
  in_stock: boolean;
  status: "in_stock" | "out_of_stock";
}

export interface Warehouse {
  id: number;
  code: string;
  name: string;
  warehouse_type: string;
  city: string;
  state: string;
  pin_code: string;
  country_code: string;
  is_active: boolean;
  is_default: boolean;
}

export interface WarehouseLocation {
  id: number;
  warehouse: number;
  warehouse_code: string;
  parent_location: number | null;
  code: string;
  name: string;
  location_type: string;
  capacity: number | null;
  is_sellable: boolean;
  is_active: boolean;
}

export interface StockPolicy {
  id: number;
  code: string;
  name: string;
  tracking_method: string;
  fulfillment_method: string;
  allow_backorder: boolean;
  allow_preorder: boolean;
  reservation_enabled: boolean;
  batch_tracking_enabled: boolean;
  serial_tracking_enabled: boolean;
  expiry_tracking_enabled: boolean;
  is_active: boolean;
}

export interface InventoryLevel {
  id: number;
  variant_id: number;
  warehouse: number;
  warehouse_code: string;
  warehouse_location: number | null;
  stock_policy: number | null;
  quantity_on_hand: number;
  quantity_reserved: number;
  quantity_allocated: number;
  quantity_damaged: number;
  quantity_quarantine: number;
  quantity_in_transit: number;
  available_to_sell: number;
  last_stock_count_at: string | null;
  updated_at: string;
}

export interface InventoryMovement {
  id: number;
  variant_id: number;
  warehouse: number;
  movement_type: string;
  quantity: number;
  reference_type: string;
  reference_id: string;
  notes: string;
  created_at: string;
}

export interface InventoryAdjustment {
  id: number;
  warehouse: number;
  warehouse_location: number | null;
  variant_id: number;
  adjustment_type: string;
  reason: string;
  quantity: number;
  status: string;
  created_at: string;
}

export interface InventoryTransfer {
  id: number;
  transfer_number: string;
  source_warehouse: number;
  destination_warehouse: number;
  status: string;
  dispatched_at: string | null;
  received_at: string | null;
  created_at: string;
}

export interface Supplier {
  id: number;
  code: string;
  name: string;
  contact_person: string;
  email: string;
  phone: string;
  gstin: string;
  lead_time_days: number;
  is_active: boolean;
}

export interface PurchaseOrder {
  id: number;
  purchase_order_number: string;
  supplier: number;
  warehouse: number;
  status: string;
  order_date: string;
  expected_delivery_date: string | null;
  total_amount: string;
}

export interface GoodsReceipt {
  id: number;
  receipt_number: string;
  purchase_order: number;
  warehouse: number;
  supplier_invoice_number: string;
  status: string;
  quality_status: string;
  received_date: string;
}

export interface ReorderRule {
  id: number;
  variant_id: number;
  warehouse: number;
  minimum_stock: number;
  reorder_point: number;
  reorder_quantity: number;
  maximum_stock: number;
  is_active: boolean;
}

export interface InventoryReportSummary {
  total_on_hand_units: number;
  total_available_to_sell: number;
  low_stock_count: number;
  out_of_stock_count: number;
  known_batch_valuation_inr: string;
  batches_missing_cost: number;
  serial_count: number;
  warehouse_count: number;
}

export const inventoryApi = {
  getPublicAvailability: (variantId: number) =>
    apiRequest<PublicStockAvailability>(`/inventory/availability/${variantId}/`),

  listWarehouses: () => apiRequest<Warehouse[]>("/admin/inventory/warehouses/"),
  createWarehouse: (payload: Partial<Warehouse>) =>
    apiRequest<Warehouse>("/admin/inventory/warehouses/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listLocations: () => apiRequest<WarehouseLocation[]>("/admin/inventory/locations/"),
  listPolicies: () => apiRequest<StockPolicy[]>("/admin/inventory/policies/"),
  listLevels: () => apiRequest<InventoryLevel[]>("/admin/inventory/levels/"),
  listMovements: () => apiRequest<InventoryMovement[]>("/admin/inventory/ledger/"),

  listAdjustments: () => apiRequest<InventoryAdjustment[]>("/admin/inventory/adjustments/"),
  createAdjustment: (payload: Partial<InventoryAdjustment>) =>
    apiRequest<InventoryAdjustment>("/admin/inventory/adjustments/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  approveAdjustment: (id: number) =>
    apiRequest<InventoryAdjustment>(`/admin/inventory/adjustments/${id}/approve/`, {
      method: "POST",
    }),

  listTransfers: () => apiRequest<InventoryTransfer[]>("/admin/inventory/transfers/"),
  listReorderRules: () => apiRequest<ReorderRule[]>("/admin/inventory/reorder-rules/"),

  listSuppliers: () => apiRequest<Supplier[]>("/admin/inventory/suppliers/"),
  createSupplier: (payload: Partial<Supplier>) =>
    apiRequest<Supplier>("/admin/inventory/suppliers/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listPurchaseOrders: () => apiRequest<PurchaseOrder[]>("/admin/inventory/purchase-orders/"),
  listGoodsReceipts: () => apiRequest<GoodsReceipt[]>("/admin/inventory/goods-receipts/"),
  getReports: () => apiRequest<InventoryReportSummary>("/admin/inventory/reports/"),
};
