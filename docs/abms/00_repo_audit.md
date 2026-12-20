# ABMS audit of AVN Nexora (2026-12-17)

Scope: how the ABMS specification (billing, POS, MRP/labels, inventory, offline, printing) fits the
code that already exists. Method: read of the repository; the new `labels` app was built and tested
against it (PostgreSQL 16, Django 6.1.4).

## 1. The spec's stack is not this repo's stack

| Spec says | Repo has | Consequence |
| --- | --- | --- |
| React (Vite-style) | **Next.js 16 (App Router), React 19, Tailwind** | POS and Label Studio are Next.js pages under `frontend/src/app/admin/`. `frontend/AGENTS.md` says to read `node_modules/next/dist/docs/` first. |
| UUID primary keys | `BigAutoField` integer keys everywhere | New apps follow the repo (integer keys). |
| Redis + Celery | Same | Reuse. |
| Cloudinary for documents | Private files on server disk (`PRIVATE_STORAGE_ROOT`), expiring links | Label PDFs are rendered on demand from a snapshot, so no stored file can go missing. |
| Wagtail | `editorial` + `cms` apps | Untouched. |

## 2. Most of the spec already exists

| Spec module | Already in the repo | Real gap |
| --- | --- | --- |
| Invoicing, GST, credit notes | `invoices` (immutable, per-Seller numbering with row lock, PDF, credit-note trigger), `tax` (HSN/SAC, effective-dated, CGST/SGST/IGST, inclusive/exclusive, cess), `checkout.Seller` | Invoice is `OneToOne` with `Order`; `Order.customer_email` is required (a walk-in has no email); invoice PDF is a minimal hand-written PDF |
| Stock ledger | `inventory`: `InventoryLevel`, append-only `InventoryMovement` (with `idempotency_key`), reservations, transfers, adjustments, batches, serials, daily reconciliation, tests that forbid stock writes outside the service | No unit cost on movements (profit reports need it) |
| Warehouses, PO, GRN, suppliers | `inventory` (`Warehouse` has a `retail_store` type, `Supplier`, `PurchaseOrder`, `GoodsReceipt`) | none of note |
| Warranty | `returns.WarrantyRegistration`, `WarrantyClaim` | printed warranty labels |
| Shipments, couriers | `shipping`, `integrations/shipping.py` | shipping label PDF |
| Outbox / domain events | `events.DomainEvent`, `emit()` | new event types for POS |
| Audit, RBAC, flags, MFA | `audit`, `accounts.rbac`, `common.flags` | new permissions (added) |
| Payments | `payments` (Razorpay; `provider_order_id` unique; reconciled against the provider) | cash/UPI/card at a counter |
| Accounting export | `accounting` | journal posting (later) |
| **POS** | `SalesChannel.Type.POS` exists as a label only | everything |
| **Barcodes / labels** | none (`ProductVariant` has no barcode field) | everything (done in L1) |
| **Offline sync** | none (roadmap: backlog behind flags) | everything |
| **Print agent** | none | everything |
| **Branches / multi-organisation** | `Seller` (legal entity) and `Warehouse` (`retail_store`). `b2b.Organisation` is a *customer*, not a tenant | decide below |

### Name collisions to avoid
`printing` is the **3D-print customer workflow** (and `PrinterProfile` exists there); `manufacturing.Printer`
is a 3D printer; `inventory.PurchaseOrder` and `b2b.PurchaseOrder` both exist; `invoices`, `inventory`,
`accounting`, `audit`, `integrations`, `quotations`, `returns` exist. So the spec's `organization`,
`billing`, `invoicing`, `payments`, `warehouse`, `procurement`, `suppliers`, `warranty` and `printing`
apps **must not be created**. New apps: `labels` (done), `pos`, `labelprint` (agent API), `offline_sync`.

## 3. Rules the repo enforces (new code must follow them)

* An app never imports another app's `models.py`; it calls that app's `services.py`
  (`docs/ARCHITECTURE.md`). Done: `labels` reads the catalogue through `catalog.services`
  (one additive function, `get_variant_label_data`).
* `ATOMIC_REQUESTS` is off. Services open their own `transaction.atomic()`; `IntegrityError` is caught
  only around an `atomic` block; audit rows are written in the same transaction
  (`common/transactionguard.py`, enforced by a test).
* `select_for_update` + nullable `select_related` is banned (`common/lockguard.py`).
* Every API route is checked by `common/tests/test_permission_matrix.py`: anonymous and customer users must be refused.
* New surfaces stay behind a feature flag (`ROADMAP.md`: POS and offline sync are backlog).
* Launch status is **NO-GO** (`LAUNCH_GATE.md`); owner's L-06 requires a CA review of GST output.

## 4. Decisions that replace the spec's

1. **A POS sale is an `Order` on a POS channel** (`SalesChannel.type="pos"`), not a new `SalesInvoice`.
   It reuses `issue_invoice_for_order`, the tax engine, stock commit, credit notes and events. Needed
   first: make `Order.customer_email` optional for walk-ins (migration on a live table, review it) and
   let the invoice show "walk-in".
2. **Branch** = a `Warehouse` of type `retail_store` plus a `Seller`. Add a `pos.Terminal` that points at both. No
   new `Organization` model until a second legal entity is real; `Seller` already supports it.
3. **POS tenders** (cash, UPI at the counter, card machine) get their own `pos.Tender` rows. They are
   not `payments.Payment`, whose gateway id is unique and which the reconciler checks against Razorpay.
4. **Offline numbering**: pre-allocated number blocks per terminal. The existing `InvoiceCounter` is
   per seller, so blocks need a new table and a design review. Never renumber a printed receipt.
5. **Costing**: add `unit_cost` to the ledger before any profit report.
6. **Label legality**: the data dictionary is data only. `labels.services.compliance_warnings` lists
   missing declarations as warnings; what a product legally needs (Legal Metrology) is for the
   owner's adviser to confirm.

## 5. Done in this change (phase L1: labels and barcodes)

Backend app `labels`, flag `label_management` (off by default). See `docs/abms/labels_api.md`.

* `BarcodeIdentifier`: EAN-13 (own check-digit validation; ReportLab would draw a wrong one) and
  Code 128; in-store numbers from the `200` range; unique value; one primary per variant.
* Layout as validated JSON (`labels/schema.py`): text, barcode, qr, line, rect; whitelisted
  variables; nothing is evaluated.
* Versioned templates: draft, publish, archive; a published version cannot change.
* Jobs keep a data snapshot; first print and every reprint are logged (reprint needs a reason);
  PDFs are rendered on demand, identical each time.
* Roll or A4 sheet grid output; rupee sign needs DejaVu fonts (added to the Dockerfile; without them
  the renderer prints `Rs.`).
* Seven starter templates (`manage.py seed_label_templates`).
* New permissions `manage_labels` (design, publish, assign barcodes) and `print_labels`.
* 25 tests; repo guard tests (654), plus accounts, catalog, inventory, invoices, orders, events,
  audit and the rest of `common` all pass.

**Also done (L2):** Next.js Label Studio, template list and print screens (see `labels_api.md`).

**Also done (L3):** ZPL output; `labelprint` print queue (server side of the print agent). A QR-data injection bug in the first ZPL version was found and fixed with a regression test.

**Not done:** the Windows agent, image elements (logo/product picture), A4 sheet-grid editing in the Studio (the API supports it), ZPL/ESC-POS
output, `LabelRule` auto-selection UI (`suggest_template_code` exists), print-agent, reprint approval workflow.
