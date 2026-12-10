import type { Address, UserProfile } from "../auth";
import type {
  Brand, Category, PaginatedProducts, Product, ProductMedia, ProductVariant,
} from "../catalog";
import type {
  GoodsReceipt, InventoryAdjustment, InventoryLevel, InventoryMovement, InventoryTransfer,
  PurchaseOrder, ReorderRule, StockPolicy, Supplier, Warehouse, WarehouseLocation,
} from "../inventory";
import type { PrinterDto, PrintJobDto, SpoolDto } from "../manufacturing";
import type { MediaAsset, MediaFolder } from "../media";
import type { PersonalisedOrderDto, PersonalisedProductTypeDto } from "../personalised";
import type { ModelConfigurationDto, ModelFileDto, PrinterProfileDto } from "../printing";
import type { QuoteRequestDto, QuoteStatusHistoryDto } from "../quotations";
import type { Agrees, Expect, Schema } from "./agreement";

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
  Expect<Agrees<MediaFolder, Schema["MediaFolder"]>>,
  Expect<Agrees<MediaAsset, Schema["MediaAsset"]>>,
  Expect<Agrees<PersonalisedProductTypeDto, Schema["PersonalisedProductType"]>>,
  Expect<Agrees<PersonalisedOrderDto, Schema["PersonalisedOrder"]>>,
  Expect<Agrees<ModelFileDto, Schema["ModelFile"]>>,
  Expect<Agrees<PrinterProfileDto, Schema["PrinterProfile"]>>,
  Expect<Agrees<ModelConfigurationDto, Schema["ModelConfiguration"]>>,
  Expect<Agrees<QuoteStatusHistoryDto, Schema["QuoteStatusHistory"]>>,
  Expect<Agrees<QuoteRequestDto, Schema["QuoteRequest"]>>,
];
