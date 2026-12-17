# Screens per role

What each role can open today. The rules behind it are in the [access control matrix](../09-security/ACCESS_CONTROL_MATRIX.md).

| Role | Shop staff page | Django admin: can open | Cannot yet |
| --- | --- | --- | --- |
| Customer | — | — | — |
| Product Manager | `/admin/products` | — | Products, prices, tax |
| Inventory Manager | `/admin/inventory` | — | Stock levels, adjustments, transfers |
| Order Manager | `/admin/orders` | Orders, returns, with actions | Shipments, delivery areas |
| Quotation Manager | `/admin/quotations` | — | Quotes, pricing settings |
| Manufacturing Operator | `/admin/manufacturing` | Print jobs | Printers, spools |
| Finance | `/admin/finance` | Orders, payments, refunds, returns, differences, sellers | Invoices, accounting exports |
| Support Agent | — | — | Tickets |
| Marketing | `/admin/marketing` | — | Coupons, banners |
| Content Editor | — | — | Pages, pictures |
| Admin | All | The screens that Order Manager, Operator and Finance can open | All others |
| Super Admin | All | Same as Admin, unless the account is also a Django superuser | |

**Why so little:** the roles hold the named permissions of the API, but Django admin asks for its own permissions per table. Only some screens accept the named ones. Until that is fixed, use a superuser account for the rest ([PROD-080](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-080)).

Do not give table permissions to a role by hand: each new customer registration resets the roles to their standard, and the addition is lost. Give them to the **person** instead.

Wagtail has its own groups. An editor needs one of them, whatever the role is.
