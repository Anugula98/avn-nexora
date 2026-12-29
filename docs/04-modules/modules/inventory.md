# Inventory and procurement

`inventory` · Partially implemented: no screen receives goods against a supplier order

## Business purpose

Stock per warehouse, holds, ledger, transfers, suppliers and purchase orders.

## Design

`InventoryLevel` holds quantities, `InventoryReservation` holds cart reservations and `InventoryMovement` is the ledger. Every change locks the rows and writes the ledger in the same transaction. Available stock is on hand less reserved, allocated, damaged and quarantine. The tables `StockLevel`, `StockMovement` and `StockReservation` are frozen history.

## Features

- Warehouses, zones and bins
- Cart holds
- Adjustments with approval
- Transfers
- Batches
- Serial numbers
- Counts
- Reorder rules
- Suppliers and supplier orders; *Receive goods* on a supplier order adds the accepted units to stock
- Low stock email
- Daily comparison with the ledger
- Stock per godown for the scanner and the admin home (read only)

## Rules

- Stock cannot go below what is reserved ([BR-R09](../../01-business/BUSINESS_RULES.md)).
- A cart hold lasts 15 minutes by default ([BR-R10](../../01-business/BUSINESS_RULES.md)).
- Stock in a bin marked not sellable is never sold ([BR-R11](../../01-business/BUSINESS_RULES.md)).
- The ledger cannot be changed.
- A change of more than 10 units (`STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT`) typed on the staff stock page, in *Quick adjust warehouse stock* or as a stock adjustment waits until someone other than its asker approves it under *Stock Adjustments*. Opening stock and stock counts are exempt.

### Stock figures

Available = on hand − reserved − allocated − damaged − in quarantine, without bins that are marked as not sellable.

Each change writes one ledger entry with a kind, such as `opening_stock`, `sale`, `sale_cancel`, `customer_return`, `adjustment_in`, `adjustment_out`, `transfer_out`, `transfer_in`, `purchase_receipt` or `manufacturing_consumption`. A repeat key stops double entries.

### Starting places

A new database has the warehouse `AVN-WH-001` with the bins `RECV`, `FIL`, `RES`, `PRN`, `SCN`, `ACC`, `SPR`, `FG`, `RAW`, `PACK`, `RET`, `QC` and `DMG`, and the stock policies `ready-stock`, `batch-tracked`, `serial-tracked`, `made-to-order` and `service-capacity`.

## Screens

Django admin: *Warehouse & Procurement*. A staff page exists at `/admin/inventory`.

## Permissions

`accounts.manage_inventory`.

## Processes

[PROC-004](../../05-processes/PROCESS_CATALOG.md), [PROC-021](../../05-processes/PROCESS_CATALOG.md), [PROC-022](../../05-processes/PROCESS_CATALOG.md), [PROC-024](../../05-processes/PROCESS_CATALOG.md)

## Integrations

None.

## Testing

Every path that changes stock, simultaneous buyers, the ledger comparison, counts and unsellable bins.

## Known limitations

- No screen receives goods against a supplier order ([PROD-050](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-050)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-069 | [`inventory.Warehouse`](../../06-database/tables/inventory.md#db-069--inventorywarehouse) | Places where stock is kept |
| DB-079 | [`inventory.Supplier`](../../06-database/tables/inventory.md#db-079--inventorysupplier) | Companies we buy from |
| DB-070 | [`inventory.StockLevel`](../../06-database/tables/inventory.md#db-070--inventorystocklevel) | Old stock quantities, replaced by inventory.InventoryLevel |
| DB-071 | [`inventory.StockMovement`](../../06-database/tables/inventory.md#db-071--inventorystockmovement) | Old stock history, replaced by inventory.InventoryMovement |
| DB-072 | [`inventory.StockReservation`](../../06-database/tables/inventory.md#db-072--inventorystockreservation) | Old cart holds, replaced by inventory.InventoryReservation |
| DB-073 | [`inventory.WarehouseLocation`](../../06-database/tables/inventory.md#db-073--inventorywarehouselocation) | Zones, racks and bins; a bin can be marked not sellable |
| DB-081 | [`inventory.StockPolicy`](../../06-database/tables/inventory.md#db-081--inventorystockpolicy) | How a variant is tracked and whether it may be back-ordered |
| DB-074 | [`inventory.InventoryLevel`](../../06-database/tables/inventory.md#db-074--inventoryinventorylevel) | Current stock per variant, warehouse and bin: the single source of truth |
| DB-075 | [`inventory.InventoryBatch`](../../06-database/tables/inventory.md#db-075--inventoryinventorybatch) | Stock received together, with dates and quality status |
| DB-076 | [`inventory.SerialNumber`](../../06-database/tables/inventory.md#db-076--inventoryserialnumber) | Individually tracked units |
| DB-008 | [`inventory.InventoryMovement`](../../06-database/tables/inventory.md#db-008--inventoryinventorymovement) | Every stock change |
| DB-077 | [`inventory.InventoryReservation`](../../06-database/tables/inventory.md#db-077--inventoryinventoryreservation) | Stock held for a cart |
| DB-009 | [`inventory.InventoryAdjustment`](../../06-database/tables/inventory.md#db-009--inventoryinventoryadjustment) | Requested corrections that need approval |
| DB-010 | [`inventory.InventoryTransfer`](../../06-database/tables/inventory.md#db-010--inventoryinventorytransfer) | Stock moved between warehouses |
| DB-082 | [`inventory.InventoryTransferItem`](../../06-database/tables/inventory.md#db-082--inventoryinventorytransferitem) | Lines of a stock transfer |
| DB-078 | [`inventory.ReorderRule`](../../06-database/tables/inventory.md#db-078--inventoryreorderrule) | When and how much to reorder per variant and warehouse |
| DB-080 | [`inventory.SupplierProduct`](../../06-database/tables/inventory.md#db-080--inventorysupplierproduct) | What each supplier sells, with price and lead time |
| DB-011 | [`inventory.PurchaseOrder`](../../06-database/tables/inventory.md#db-011--inventorypurchaseorder) | Orders to suppliers |
| DB-084 | [`inventory.PurchaseOrderItem`](../../06-database/tables/inventory.md#db-084--inventorypurchaseorderitem) | Lines of a supplier order |
| DB-012 | [`inventory.GoodsReceipt`](../../06-database/tables/inventory.md#db-012--inventorygoodsreceipt) | Goods received against a supplier order |
| DB-083 | [`inventory.GoodsReceiptItem`](../../06-database/tables/inventory.md#db-083--inventorygoodsreceiptitem) | Lines of a goods receipt |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `find_stock_mismatches` | `inventory/reconciliation.py` | Rows whose quantities differ from the ledger or the reservations. |
| `report_stock_mismatches` | `inventory/reconciliation.py` | Log every mismatch and email the Inventory Managers. Returns how many there are. |
| `get_available_to_sell` | `inventory/services.py` | Storefront available quantity for one variant (same figure the WMS views show). |
| `get_stock_status_map` | `inventory/services.py` | Batch-fetch stock availability for a list of variant IDs. |
| `get_held_quantities` | `inventory/services.py` | Pieces per variant that this cart holds. They are no longer available to anybody else. |
| `get_in_stock_variant_ids` | `inventory/services.py` | Return IDs of variants with positive available-to-sell stock. |
| `reserve_stock` | `inventory/services.py` | Atomically reserve stock for a cart/buyer using row-level locking. |
| `release_reservation` | `inventory/services.py` | Release active reservations for an owner key. |
| `release_expired_reservations` | `inventory/services.py` | Release all expired active reservations and check low-stock thresholds. |
| `low_stock_variant_ids` | `inventory/services.py` | — |
| `stocked_variant_ids` | `inventory/services.py` | Variants with a stock row in a godown that sells, also when it says zero. |
| `low_stock_level_ids` | `inventory/services.py` | Stock rows at or below their reorder point, for the admin list and its home page. |
| `check_low_stock_alerts` | `inventory/services.py` | Notify Inventory Managers when any row is at or below its reorder point. |
| `get_reorder_point` | `inventory/services.py` | — |
| `adjust_stock` | `inventory/services.py` | Adjust on-hand stock on the warehouse-level row, write the ledger and audit log. |
| `list_active_warehouses` | `inventory/services.py` | Return (id, code, name) tuples for active warehouses. |
| `get_stock_by_warehouse` | `inventory/services.py` | Read only: one row per godown that holds the variant, for staff screens (scanner). |
| `get_stock_per_warehouse_summary` | `inventory/services.py` | Read only: units on hand and variants held per active godown, for the seller dashboard. |
| `request_stock_change` | `inventory/services.py` | A stock change typed by staff: applied now, or saved for a second person to approve. |
| `consume_spool_from_inventory` | `inventory/services.py` | Deduct 1 spool unit from inventory and return the InventoryMovement ID. |
| `commit_reservation` | `inventory/services.py` | Convert an active reservation into a committed sale; returns the warehouse ID. |
| `restore_committed_stock` | `inventory/services.py` | Put committed stock back (order cancelled before shipment, or an approved return). |
| `release_expired_reservations_task` | `inventory/tasks.py` | Periodic Celery task to release expired cart reservations. |
| `reconcile_stock_task` | `inventory/tasks.py` | Daily: compare stock with the ledger and alert on differences (never corrects). |
| `import_wms_csv_row` | `inventory/wms_csv.py` | — |
| `import_wms_csv_text` | `inventory/wms_csv.py` | — |
| `export_wms_csv_text` | `inventory/wms_csv.py` | — |
| `record_opening_stock` | `inventory/wms_services.py` | Idempotently record opening stock and create an immutable InventoryMovement. |
| `record_stock_recount` | `inventory/wms_services.py` | Make a warehouse's on-hand total for one variant equal a physical count. |
| `approve_adjustment` | `inventory/wms_services.py` | Apply a pending stock change. |
| `dispatch_transfer` | `inventory/wms_services.py` | — |
| `receive_transfer` | `inventory/wms_services.py` | — |
| `receive_goods_against_po` | `inventory/wms_services.py` | Create GoodsReceipt, enforce PO limits, increment stock, and write ledger movements. |
| `get_inventory_reports` | `inventory/wms_services.py` | Build stock availability, low-stock, expiring batch, and valuation summary. |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `release-expired-stock-reservations` | `inventory.tasks.release_expired_reservations_task` | every 300 s |
| `reconcile-stock-ledger` | `inventory.tasks.reconcile_stock_task` | daily at 04:05 (Indian time) |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-151](../../07-api/api-modules/inventory.md#api-151--get-apiv1admininventoryadjustments) | GET `/api/v1/admin/inventory/adjustments/` | Staff: `accounts.manage_inventory` |
| [API-152](../../07-api/api-modules/inventory.md#api-152--post-apiv1admininventoryadjustments) | POST `/api/v1/admin/inventory/adjustments/` | Staff: `accounts.manage_inventory` |
| [API-153](../../07-api/api-modules/inventory.md#api-153--post-apiv1admininventoryadjustmentsintadj_idapprove) | POST `/api/v1/admin/inventory/adjustments/<int:adj_id>/approve/` | Staff: `accounts.manage_inventory` |
| [API-154](../../07-api/api-modules/inventory.md#api-154--get-apiv1admininventorybatches) | GET `/api/v1/admin/inventory/batches/` | Staff: `accounts.manage_inventory` |
| [API-155](../../07-api/api-modules/inventory.md#api-155--post-apiv1admininventorybatches) | POST `/api/v1/admin/inventory/batches/` | Staff: `accounts.manage_inventory` |
| [API-156](../../07-api/api-modules/inventory.md#api-156--get-apiv1admininventorygoods-receipts) | GET `/api/v1/admin/inventory/goods-receipts/` | Staff: `accounts.manage_inventory` |
| [API-157](../../07-api/api-modules/inventory.md#api-157--get-apiv1admininventoryledger) | GET `/api/v1/admin/inventory/ledger/` | Staff: `accounts.manage_inventory` |
| [API-158](../../07-api/api-modules/inventory.md#api-158--get-apiv1admininventorylevels) | GET `/api/v1/admin/inventory/levels/` | Staff: `accounts.manage_inventory` |
| [API-159](../../07-api/api-modules/inventory.md#api-159--get-apiv1admininventorylocations) | GET `/api/v1/admin/inventory/locations/` | Staff: `accounts.manage_inventory` |
| [API-160](../../07-api/api-modules/inventory.md#api-160--post-apiv1admininventorylocations) | POST `/api/v1/admin/inventory/locations/` | Staff: `accounts.manage_inventory` |
| [API-161](../../07-api/api-modules/inventory.md#api-161--get-apiv1admininventorymovements) | GET `/api/v1/admin/inventory/movements/` | Staff: `accounts.manage_inventory` |
| [API-162](../../07-api/api-modules/inventory.md#api-162--get-apiv1admininventorypolicies) | GET `/api/v1/admin/inventory/policies/` | Staff: `accounts.manage_inventory` |
| [API-163](../../07-api/api-modules/inventory.md#api-163--post-apiv1admininventorypolicies) | POST `/api/v1/admin/inventory/policies/` | Staff: `accounts.manage_inventory` |
| [API-164](../../07-api/api-modules/inventory.md#api-164--get-apiv1admininventorypurchase-orders) | GET `/api/v1/admin/inventory/purchase-orders/` | Staff: `accounts.manage_inventory` |
| [API-165](../../07-api/api-modules/inventory.md#api-165--get-apiv1admininventoryreorder-rules) | GET `/api/v1/admin/inventory/reorder-rules/` | Staff: `accounts.manage_inventory` |
| [API-166](../../07-api/api-modules/inventory.md#api-166--post-apiv1admininventoryreorder-rules) | POST `/api/v1/admin/inventory/reorder-rules/` | Staff: `accounts.manage_inventory` |
| [API-167](../../07-api/api-modules/inventory.md#api-167--get-apiv1admininventoryreports) | GET `/api/v1/admin/inventory/reports/` | Staff: `accounts.manage_inventory` |
| [API-168](../../07-api/api-modules/inventory.md#api-168--get-apiv1admininventoryreservations) | GET `/api/v1/admin/inventory/reservations/` | Staff: `accounts.manage_inventory` |
| [API-169](../../07-api/api-modules/inventory.md#api-169--get-apiv1admininventoryserials) | GET `/api/v1/admin/inventory/serials/` | Staff: `accounts.manage_inventory` |
| [API-170](../../07-api/api-modules/inventory.md#api-170--post-apiv1admininventoryserials) | POST `/api/v1/admin/inventory/serials/` | Staff: `accounts.manage_inventory` |
| [API-171](../../07-api/api-modules/inventory.md#api-171--get-apiv1admininventorystock) | GET `/api/v1/admin/inventory/stock/` | Staff: `accounts.manage_inventory` |
| [API-172](../../07-api/api-modules/inventory.md#api-172--post-apiv1admininventorystock) | POST `/api/v1/admin/inventory/stock/` | Staff: `accounts.manage_inventory` |
| [API-173](../../07-api/api-modules/inventory.md#api-173--get-apiv1admininventorysupplier-products) | GET `/api/v1/admin/inventory/supplier-products/` | Staff: `accounts.manage_inventory` |
| [API-174](../../07-api/api-modules/inventory.md#api-174--post-apiv1admininventorysupplier-products) | POST `/api/v1/admin/inventory/supplier-products/` | Staff: `accounts.manage_inventory` |
| [API-175](../../07-api/api-modules/inventory.md#api-175--get-apiv1admininventorysuppliers) | GET `/api/v1/admin/inventory/suppliers/` | Staff: `accounts.manage_inventory` |
| [API-176](../../07-api/api-modules/inventory.md#api-176--post-apiv1admininventorysuppliers) | POST `/api/v1/admin/inventory/suppliers/` | Staff: `accounts.manage_inventory` |
| [API-177](../../07-api/api-modules/inventory.md#api-177--get-apiv1admininventorytransfers) | GET `/api/v1/admin/inventory/transfers/` | Staff: `accounts.manage_inventory` |
| [API-178](../../07-api/api-modules/inventory.md#api-178--get-apiv1admininventorywarehouses) | GET `/api/v1/admin/inventory/warehouses/` | Staff: `accounts.manage_inventory` |
| [API-179](../../07-api/api-modules/inventory.md#api-179--post-apiv1admininventorywarehouses) | POST `/api/v1/admin/inventory/warehouses/` | Staff: `accounts.manage_inventory` |
| [API-180](../../07-api/api-modules/inventory.md#api-180--get-apiv1inventoryavailabilityintvariant_id) | GET `/api/v1/inventory/availability/<int:variant_id>/` | Public |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| warehouses | — |
| suppliers | — |
| stock levels | — |
| stock movements | — |
| stock reservations | — |
| warehouse locations | — |
| Stock policies | — |
| inventory levels | — |
| Inventory batches | — |
| serial numbers | — |
| inventory movements | — |
| inventory reservations | — |
| inventory adjustments | Approve selected stock adjustments |
| inventory transfers | Dispatch (takes stock from the source); Receive (adds stock at the destination) |
| reorder rules | — |
| supplier products | — |
| purchase orders | Receive goods (adds the accepted units to stock) |
| goods receipts | — |

### Commands

`python manage.py generate_inventory_review_csvs`, `python manage.py import_inventory_csv`.

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [catalog](catalog.md), [common](common.md), [events](events.md)
- **Used by:** [b2b](b2b.md), [cart](cart.md), [catalog](catalog.md), [common](common.md), [editorial](editorial.md), [labels](labels.md), [manufacturing](manufacturing.md), [notifications](notifications.md), [orders](orders.md), [returns](returns.md)
- **Tests** in `backend/inventory/tests/`: `test_adjustment_second_person.py`, `test_inventory.py`, `test_receive_goods.py`, `test_stock_paths.py`, `test_stock_reconciliation.py`, `test_stock_recount.py`, `test_stock_single_source.py`, `test_unsellable_bins.py`, `test_wms_procurement.py`

<!-- generated:end -->
