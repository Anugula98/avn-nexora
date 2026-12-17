> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Inventory Admin Guide

All 18 WMS & procurement models (plus preserved legacy models) are registered in Django Unfold Admin under the **Warehouse & Procurement** sidebar group in `backend/config/settings/base.py`.

## Admin Features

- **Immutable Ledger Protection**: `InventoryMovementAdmin` disables add, change, and delete in Django Admin to preserve audit integrity.
- **CSV Import Support**: `Warehouse`, `WarehouseLocation`, `StockPolicy`, `Supplier`, `SupplierProduct`, `InventoryLevel`, `InventoryBatch`, `SerialNumber`, and `ReorderRule` admins support CSV import.
- **React Admin & Storefront Components**: Reusable TypeScript/React components live in `frontend/src/components/inventory/` backed by `frontend/src/services/inventory.ts`.
