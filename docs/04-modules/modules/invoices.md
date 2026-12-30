# Invoices and credit notes

`invoices` · Implemented; not reviewed by an accountant

## Business purpose

Issues numbered, unchangeable invoices and credit notes.

## Design

Numbers come from a locked counter per seller and financial year, in the same transaction as the document, so there are no gaps. The PDF can be rebuilt from the frozen data.

## Features

- Invoice and credit note PDFs
- Amounts in words
- Signed download links
- GST summary
- Register as CSV
- Many at once: select invoices (the dates above the list pick a month), action *Download the PDFs as one ZIP* (one file each) or *Download the PDFs as one PDF* (joined page after page, to print in one go, with `pypdf`); the stored PDFs, never redrawn, up to 500 at a time. Each download is in the audit log

## Rules

- An issued document never changes ([BR-R18](../../01-business/BUSINESS_RULES.md)).
- The financial year starts on 1 April in Indian time.
- The title is *TAX INVOICE* only when the seller has a GSTIN.

## Screens

Shop: `/account/invoices`. Django admin: *Invoices*, *Credit notes*, *Invoice counters*.

## Permissions

Owner for their invoices. `accounts.manage_finance` for summary and register.

## Processes

[PROC-008](../../05-processes/PROCESS_CATALOG.md), [PROC-010](../../05-processes/PROCESS_CATALOG.md), [PROC-011](../../05-processes/PROCESS_CATALOG.md)

## Integrations

None. There is no e-invoicing connection.

## Testing

Numbering, the GST split, immutability and downloads. Edge cases are in `common` and `checkout`.

## Known limitations

- GST allows 16 characters in a number, so a prefix has at most 3 ([PROD-047](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-047)).
- No accountant has reviewed the layout ([PROD-006](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-006)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-106 | [`invoices.InvoiceCounter`](../../06-database/tables/invoices.md#db-106--invoicesinvoicecounter) | The last used invoice and credit note number per seller and year |
| DB-107 | [`invoices.Invoice`](../../06-database/tables/invoices.md#db-107--invoicesinvoice) | An issued invoice with frozen seller, buyer and line details |
| DB-108 | [`invoices.CreditNote`](../../06-database/tables/invoices.md#db-108--invoicescreditnote) | An issued credit note for an invoice |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `amount_to_inr_words` | `invoices/pdf.py` | An amount in words, such as "Rupees One Thousand Two Hundred and Fifty Paise Only". |
| `render_document` | `invoices/pdf.py` | The document as a PDF of as many pages as it needs. |
| `get_financial_year` | `invoices/services.py` | Return Indian financial year string (April–March), e.g., '2026-27'. |
| `next_sequential_number` | `invoices/services.py` | Generate gap-free sequential invoice or credit note number under concurrency. |
| `place_of_supply` | `invoices/services.py` | "29-Karnataka" for every way the state was written: rule 46 asks for name and code. |
| `taxed_delivery` | `invoices/services.py` | The delivery charge by GST rate; empty when no GST was charged on it. |
| `render_invoice_pdf` | `invoices/services.py` | The invoice as a PDF, from the stored record only, so it can be made again unchanged. |
| `read_invoice_pdf` | `invoices/services.py` | The stored PDF, or the same one rebuilt when its file is gone (hosts may wipe the disk). |
| `issue_invoice_for_order` | `invoices/services.py` | Idempotently issue an immutable GST invoice PDF for a paid order. |
| `ensure_invoices_for_user` | `invoices/services.py` | Issue any missing invoices for a customer's paid orders (e.g. when no worker is running). |
| `send_refund_receipt` | `invoices/services.py` | Email a receipt for the refund of a cancelled order that never got an invoice (PROD-035). |
| `render_credit_note_pdf` | `invoices/services.py` | The credit note, with the seller and buyer as they are on its invoice. |
| `issue_credit_note` | `invoices/services.py` | Issue a gap-free credit note linked to an existing invoice. |
| `get_invoice_id_for_order` | `invoices/services.py` | — |
| `generate_download_token` | `invoices/services.py` | — |
| `verify_download_token` | `invoices/services.py` | — |
| `get_gst_summary` | `invoices/services.py` | — |
| `export_invoice_register_csv` | `invoices/services.py` | — |
| `get_invoices_for_order_ids` | `invoices/services.py` | — |
| `issue_invoice_for_order_task` | `invoices/tasks.py` | — |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-181](../../07-api/api-modules/invoices.md#api-181--get-apiv1admininvoicesexport-csv) | GET `/api/v1/admin/invoices/export-csv/` | Staff: `accounts.manage_finance` |
| [API-182](../../07-api/api-modules/invoices.md#api-182--get-apiv1admininvoicesgst-summary) | GET `/api/v1/admin/invoices/gst-summary/` | Staff: `accounts.manage_finance` |
| [API-183](../../07-api/api-modules/invoices.md#api-183--get-apiv1invoices) | GET `/api/v1/invoices/` | Signed in |
| [API-184](../../07-api/api-modules/invoices.md#api-184--get-apiv1invoicesintinvoice_iddownload-link) | GET `/api/v1/invoices/<int:invoice_id>/download-link/` | Signed in |
| [API-185](../../07-api/api-modules/invoices.md#api-185--get-apiv1invoicesdownload) | GET `/api/v1/invoices/download/` | Signed in |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| invoice counters | — |
| invoices | Download the PDFs as one ZIP (to keep or print); Download the PDFs as one PDF (to print in one go) |
| credit notes | — |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [b2b](b2b.md), [checkout](checkout.md), [common](common.md), [events](events.md), [notifications](notifications.md), [orders](orders.md), [tax](tax.md)
- **Used by:** [accounting](accounting.md), [accounts](accounts.md), [b2b](b2b.md), [notifications](notifications.md), [orders](orders.md), [payments](payments.md), [tax](tax.md)
- **Tests** in `backend/invoices/tests/`: `test_bulk_download.py`, `test_documents.py`, `test_invoices.py`

<!-- generated:end -->
