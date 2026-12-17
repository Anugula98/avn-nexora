# User personas

Working descriptions based on what the software supports. **They are not based on interviews**; no user research is recorded in the repository.

| Persona | Goal | Uses | Where the software helps, and where it does not yet |
| --- | --- | --- | --- |
| **Maker** (retail customer) | The right filament, in stock, quickly | Shop, search, filters, comparison, cart | Compatibility with their printer is shown once staff have verified it |
| **Part designer** (custom print) | A file printed well at a fair price | Upload, 3D preview, quote, payment | Sees size and printer fit at once. STEP files wait for staff |
| **Gift buyer** (personalised) | A unique gift, no surprises | Personalised order, preview, approval | Can ask for changes. Cannot pay online for it |
| **Company buyer** | Agreed prices, approval, proper invoice | Company registration, enquiries | Requests for quote and purchase orders exist only through the API |
| **Order manager** (staff) | Ship today's orders | Django admin, *Orders* | Creates shipments and returns there |
| **Workshop operator** (staff) | Know what to print next | `/admin/manufacturing` | Sees jobs, printers and spools |
| **Finance** (staff) | No unexplained money | Django admin, *Payments*, *Reconciliation mismatches* | Daily list of differences |
| **Support agent** (staff) | Answer customers | Support API | Has no reply screen yet |
