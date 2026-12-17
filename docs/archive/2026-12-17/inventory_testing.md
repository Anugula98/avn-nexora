> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# Inventory & Procurement Testing Guide

Automated tests live in:

- `backend/inventory/tests/test_inventory.py` (concurrent stock reservations, expired reservation release, low-stock alerts, legacy RBAC)
- `backend/inventory/tests/test_wms_procurement.py` (seeded warehouse/locations/policies, `available_to_sell` & non-negative constraints, idempotent opening stock, immutable ledger, adjustment approvals, inter-warehouse transfers, PO partial/full/over-receipt validation, serial uniqueness, batch valuation, all 9 CSV import/dry-run/export types, public availability & RBAC admin APIs)

## Running Tests & Quality Checks

```powershell
pytest inventory/tests/ checkout/tests/ catalog/tests/test_catalog.py -v
python backend/manage.py check
ruff check .
mypy accounts audit common catalog inventory cart config tax pricing
```
