> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Inventory & Procurement API Reference

## Public Storefront Endpoint

- `GET /api/v1/inventory/availability/<variant_id>/`
  - Permission: `AllowAny`
  - Response: `{"variant_id": 123, "in_stock": true, "status": "in_stock"}`

## Admin Endpoints (`RBACPermission`, `accounts.manage_inventory`)

- `GET, POST /api/v1/admin/inventory/warehouses/`
- `GET, POST /api/v1/admin/inventory/locations/`
- `GET, POST /api/v1/admin/inventory/policies/`
- `GET /api/v1/admin/inventory/levels/`
- `GET, POST /api/v1/admin/inventory/batches/`
- `GET, POST /api/v1/admin/inventory/serials/`
- `GET /api/v1/admin/inventory/ledger/`
- `GET /api/v1/admin/inventory/reservations/`
- `GET, POST /api/v1/admin/inventory/adjustments/`
- `POST /api/v1/admin/inventory/adjustments/<adj_id>/approve/`
- `GET /api/v1/admin/inventory/transfers/`
- `GET, POST /api/v1/admin/inventory/reorder-rules/`
- `GET, POST /api/v1/admin/inventory/suppliers/`
- `GET, POST /api/v1/admin/inventory/supplier-products/`
- `GET /api/v1/admin/inventory/purchase-orders/`
- `GET /api/v1/admin/inventory/goods-receipts/`
- `GET /api/v1/admin/inventory/reports/`
- `GET, POST /api/v1/admin/inventory/stock/` (legacy endpoint preserved)
- `GET /api/v1/admin/inventory/movements/` (legacy endpoint preserved)
