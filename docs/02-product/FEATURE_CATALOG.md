# Feature catalogue

Status words are explained in the [documentation standards](../DOCUMENTATION_STANDARDS.md#status-words). "Flag" is a switch in Django admin, *Feature flags*.

| Area | Feature | Status | Flag |
| --- | --- | --- | --- |
| Account | Sign-up, confirmation email, password reset, addresses | Implemented | — |
| Account | Two-step login | Implemented; always required for sensitive roles | `mfa_required` (off): also ask accounts that started but did not finish the set-up |
| Account | 12 roles and named permissions | Partially implemented | — |
| Shop | Product types, variants, specifications, search, filters | Implemented | — |
| Shop | Comparison, compatibility, 3D product view, 3D home page | Implemented | — |
| Shop | Exact number of pieces left | Implemented, off by default | `show_low_stock_count` (staff must add it) |
| Cart | Holds, guest cart, wishlist | Implemented | — |
| Checkout | GST, coupons, delivery areas, guest checkout | Implemented | — |
| Checkout | Pause ordering: customers can look around but not buy; signed-in staff still can | Implemented, off by default | `ordering_paused` (off) |
| Payment | Razorpay: pay, retry, refund | Implemented, not used live | — |
| Delivery | Delhivery | Implemented, not used live | `courier_delhivery` (on) |
| Delivery | Shiprocket | Implemented, not used live | `courier_shiprocket` (off) |
| Documents | Invoices, credit notes, accounting export | Implemented | — |
| Returns | Returns, refunds, warranty | Implemented | — |
| Custom print | Upload, scan, measurement, 3D preview, estimate, quote | Implemented | — |
| Custom print | Automatic quote from a slicer | Not implemented | `slicer_auto_quote` (off) |
| Custom print | 3D model from a picture | Not implemented | `image_to_3d` (off) |
| Personalised | Upload, preview, approval | Partially implemented | — |
| Workshop | Printers, spools, jobs, quality, cost | Implemented | — |
| Workshop | Connection to Bambu Lab printers | Not implemented; [notes](../03-architecture/INTEGRATION_ARCHITECTURE.md#bambu-lab) | `bambu_lab_connector` (off) |
| Stock | Warehouses, ledger, adjustments, transfers, suppliers | Implemented | — |
| Stock | Receiving goods | Service only, no screen | — |
| Labels | Label designer, templates, barcodes, PDF labels, thermal (ZPL) printing through a Windows print agent ([ABMS](../abms/IMPLEMENTATION_TRACKER.md)) | Implemented and tested on Linux; not yet proven on Windows or real printers | `label_management` (off) |
| Companies | Registration, agreed prices, enquiries | Implemented | — |
| Companies | Requests for quote, purchase orders | API only | — |
| Support | Tickets, service requests, help articles | Implemented for customers; agents use the API | — |
| Content | Wagtail pages, blog, banners, menus, legal pages, redirects | Implemented | — |
| Content | Picture library | Implemented in Django admin | `media_master_api` (off) for its API |
| Prices | Currency rates | Table only | `fx_exchange_rates_api` (off) |
| Messages | Order emails | Implemented | — |
| Messages | SMS | Not implemented | `sms_notifications` (staff must add it; sends nothing) |
| Platform | Several sellers; marketplace for digital files | Not implemented | `multi_vendor`, `digital_marketplace` (off) |
