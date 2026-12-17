# Compliance overview

Which rules matter for a shop in India and what the software does for them. **This is not legal advice.** No lawyer or accountant has reviewed it yet ([PROD-006](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-006), [PROD-007](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-007)).

| Subject | What the software does | Open |
| --- | --- | --- |
| GST | Works out CGST, SGST, IGST; numbered invoices per financial year; credit notes; export. Without a GSTIN no GST is charged | Review by an accountant. E-invoicing and e-way bills are not built |
| Consumer rules for online shops | Seller details, total price before payment, return process, grievance contact on a page | Final policy texts |
| Privacy (Digital Personal Data Protection Act 2023) | Little data, access control, no tracking cookies | Deletion, export, retention, notice: [data privacy](DATA_PRIVACY.md) |
| Payment security (PCI DSS) | Card data is entered at Razorpay and never reaches us | The owner checks Razorpay's questionnaire |
| Messages | Only mails about orders and accounts. No SMS | SMS would need DLT registration |
| Accessibility | Automatic checks for WCAG AA | Check by a person |
| Goods that may not be printed | Terms can forbid them; staff see every file before printing | Text in the terms |
| Licences of used software | Open-source packages from PyPI and npm | No licence list has been made |

GST status: the business is **not registered yet** (owner, 2026-12-16) and sells without GST until then.

More: [data privacy](DATA_PRIVACY.md), [retention](RETENTION_POLICY.md), [checklist](COMPLIANCE_CHECKLIST.md).
