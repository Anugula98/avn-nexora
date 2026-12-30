# Compliance checklist

Nothing here is ticked yet. Write name and date next to each tick.

## Accountant

- [ ] Seller details and bank details on the invoice
- [ ] Sales without GST until registration; what changes on the day of registration
- [ ] Sales to other states without GST registration (CGST Act, section 24). The owner registers after the launch and does not hold the launch for it (2026-12-29)
- [ ] GST rates and HSN codes of the catalogue
- [ ] Invoice number format and length ([PROD-047](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-047))
- [ ] GST on delivery charges ([PROD-033](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-033))
- [ ] Layout of invoice and credit note
- [ ] Accounting export
- [ ] Confirm the rules built on 2026-12-29: company invoice after payment, or at shipping on credit; refund receipt without GST, refund voucher with GST ([PROD-054](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-054))
- [ ] E-invoicing and e-way bills: needed, and from when?

## Lawyer

- [ ] Terms, privacy, shipping, returns and warranty pages
- [ ] Personalised and custom-made goods: no return?
- [ ] Contact for complaints
- [ ] Retention periods
- [ ] Contracts with providers that handle customer data
- [ ] What may not be printed
- [ ] Self-audit for dark patterns: [evidence of 2026-12-30](DARK_PATTERN_AUDIT.md)

## Owner

- [ ] Real GSTIN entered in *Sellers*, only after the registration certificate is there
- [ ] `python manage.py prepare_launch` run with the contact for complaints, and its list of open points empty (`--check`)
- [ ] Legal name seen on product pages, footer, seller information, policies and orders
- [ ] The five policy drafts read and published; the *Fair Shopping Declaration* only after the audit
- [ ] Self-audit for dark patterns done; National Consumer Helpline partnership applied for (from 1 January 2027)
- [ ] Labels with all details (template `legal-100x150`), MRP set for every product; registered as packer with Legal Metrology within 90 days

- [ ] Razorpay's security questionnaire
- [ ] Business registration and licences for selling online
- [ ] Right to use product pictures, brand names and 3D models
- [ ] Warranty promises match the suppliers' terms
