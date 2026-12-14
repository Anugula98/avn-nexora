# Accounting export

**Needs accountant review.** These formats have not been reviewed by an accountant. Have them checked before using them for GST returns or any other filing.

Finance staff only (`manage_finance`). In Django admin open Orders & Fulfilment → Accounting Exports, add one with
a seller and a date range (at most 366 days, not in the future), then open it and choose Download once
its status is Ready. It is built by the background worker; without a worker it stays Waiting.

The download is one ZIP with a `README.txt` and the seven CSV files below.

- **Dates** are Indian dates. Both ends of the range are included. Each document counts on its own date,
  so a refund in December for a November sale is in December.
- **Text** is UTF-8 with a byte order mark, so Excel reads it correctly. Text that a spreadsheet would
  run as a formula starts with an apostrophe.
- **TOTAL** is the last row of each file and adds up the columns that end in `_inr` (rupees).
- **Checks:** an export fails instead of being handed out if the GST summary, shipping and gateway files
  do not add up to the sales register less the credit notes.
- **Access:** a download link works for 10 minutes and only for the person who opened it. Files are
  kept for 7 days. Every request, build, failure and download is in the audit log.

Not included, because the system does not record it: gateway fees and settlements, courier costs, and
the GST rate of each credit note (its GST is split over the invoice's rates in proportion).

## sales_register.csv

| Column | Meaning |
| --- | --- |
| `invoice_number` | Invoice number |
| `invoice_date` | Date of issue |
| `financial_year` | Financial year of the number series |
| `order_number` | Order |
| `buyer_name` | Recipient on the invoice |
| `buyer_gstin` | Empty for unregistered buyers |
| `place_of_supply` | State code and name |
| `subtotal_inr` | Goods before discount, without GST |
| `discount_inr` | Discount |
| `taxable_inr` | Subtotal less discount |
| `cgst_inr` | CGST |
| `sgst_inr` | SGST or UTGST |
| `igst_inr` | IGST |
| `tax_inr` | CGST + SGST + IGST |
| `shipping_inr` | Shipping charged, without GST |
| `total_inr` | Invoice total |

## gst_summary.csv

| Column | Meaning |
| --- | --- |
| `document_type` | invoice or credit_note (credit notes are negative) |
| `place_of_supply` | State code and name |
| `gst_rate` | GST percent; 'shipping' or 'rounding' for amounts that have no rate |
| `taxable_inr` | Value without GST |
| `cgst_inr` | CGST |
| `sgst_inr` | SGST or UTGST |
| `igst_inr` | IGST |
| `total_inr` | Value and GST together |

## payments.csv

| Column | Meaning |
| --- | --- |
| `payment_date` | Date the money was captured |
| `order_number` | Order |
| `provider` | Payment gateway |
| `provider_payment_id` | Payment id at the gateway |
| `status` | Payment status now |
| `amount_inr` | Amount captured, before any refund |

## refunds.csv

| Column | Meaning |
| --- | --- |
| `refund_date` | Date the refund was made |
| `order_number` | Order |
| `provider` | Payment gateway |
| `provider_payment_id` | Payment that was refunded |
| `provider_refund_id` | Refund id at the gateway |
| `status` | pending, processed or failed |
| `requested_amount` | Amount asked for (not added up) |
| `refunded_inr` | The same amount, or 0 if the refund failed |
| `reason` | Reason |

## credit_notes.csv

| Column | Meaning |
| --- | --- |
| `credit_note_number` | Credit note number |
| `credit_note_date` | Date of issue |
| `financial_year` | Financial year of the number series |
| `invoice_number` | Invoice it corrects |
| `invoice_date` | Date of that invoice |
| `order_number` | Order |
| `buyer_gstin` | Empty for unregistered buyers |
| `place_of_supply` | State code and name |
| `value_inr` | Credit without GST |
| `cgst_inr` | CGST reversed |
| `sgst_inr` | SGST or UTGST reversed |
| `igst_inr` | IGST reversed |
| `tax_inr` | CGST + SGST + IGST |
| `total_inr` | Credit note total |
| `reason` | Reason |

## shipping_charges.csv

| Column | Meaning |
| --- | --- |
| `invoice_number` | Invoice number |
| `invoice_date` | Date of issue |
| `order_number` | Order |
| `place_of_supply` | State code and name |
| `shipping_inr` | Shipping charged to the customer (not what the courier charges you) |

## gateway_reconciliation.csv

| Column | Meaning |
| --- | --- |
| `order_number` | Order with a payment, refund, invoice or credit note in the range |
| `captured_inr` | Payments captured in the range |
| `refunded_inr` | Refunds in the range, except failed ones |
| `net_received_inr` | Captured less refunded |
| `invoiced_inr` | Invoices issued in the range |
| `credited_inr` | Credit notes issued in the range |
| `net_invoiced_inr` | Invoiced less credited |
| `difference_inr` | Net received less net invoiced; explain every value that is not 0 |
| `open_gateway_issues` | Unresolved differences: gateway status, our amount, gateway amount |
