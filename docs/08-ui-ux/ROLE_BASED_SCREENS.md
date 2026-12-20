# Screens per role

What each role can open today. The rules behind it are in the [access control matrix](../09-security/ACCESS_CONTROL_MATRIX.md).

In Django admin each role **sees** the tables of its apps and **adds and changes** them where the table says "edit". No role deletes: setup data is switched off instead, and business records are kept. Only a Django superuser can delete.

| Role | Shop staff page | Django admin: add and change | Django admin: view only |
| --- | --- | --- | --- |
| Customer | — | — | — |
| Product Manager | `/admin/products` | Products, variants, attributes, pictures, prices, tax rates and codes | Price history |
| Inventory Manager | `/admin/inventory` | Warehouses, locations, stock levels, adjustments, transfers, batches, suppliers, supplier orders | Stock ledger, reservations, old stock tables |
| Order Manager | `/admin/orders` | Orders (with actions), shipments, delivery areas, shipping rates, returns, warranties, return settings | — |
| Quotation Manager | `/admin/quotations` | Quotes, quote settings, print options and prices, personalised orders, companies, company quotes and orders | 3D files |
| Manufacturing Operator | `/admin/manufacturing` | Print jobs, printers, spools | Print options, personalised orders, 3D files |
| Finance | `/admin/finance` | Payments, refunds, differences, sellers, accounting exports (request) | Invoices, credit notes, invoice numbers, tax tables, checkout sessions |
| Support Agent | — | Tickets (with reply), service requests, help articles, canned replies | Returns and warranties (warranty actions work) |
| Marketing | `/admin/marketing` | Coupons | Coupon use |
| Content Editor | — | CMS pages, banners, blog, navigation, redirects, About settings | — |
| Admin | All | Every table except the view-only ones below | Ledgers, audit log, events, invoices, invoice numbers |
| Super Admin | All | Same as Admin, unless the account is also a Django superuser | |

**Never edited by hand, by any role:** audit log, domain events, stock ledgers and reservations, invoices, credit notes, the invoice number counter, price history, checkout sessions, 3D files and accounting exports. The services write them. Some screens also check a named permission for their actions (for example *Approve return* needs the Order Manager's `manage_order`); the [access control matrix](../09-security/ACCESS_CONTROL_MATRIX.md) lists them.

The rules live in `backend/accounts/rbac.py` (`ROLE_ADMIN_ACCESS`, `VIEW_ONLY_MODELS`). Every `migrate`, so every deploy, sets each role back to them. Do not give extra table permissions to a group: the next deploy takes them away. Give them to the **person** instead, and only for a while.

Wagtail has its own groups. An editor needs one of them, whatever the role is.
