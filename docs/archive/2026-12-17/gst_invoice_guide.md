> **Archived on 2026-12-17.** Not maintained. The [archive list](README.md) names the current document.

# GST Invoice Guide

`invoices.services.issue_invoice_for_order` delegates tax math through `checkout.tax.calculate_gst_for_lines` (backed by `tax.services.calculate_gst_breakdown`) and stores immutable `seller_snapshot`, `buyer_snapshot`, `lines_snapshot`, `cgst_inr`, `sgst_inr`, `igst_inr`, `buyer_gstin`, and `place_of_supply` on `Invoice` and `CreditNote`.
