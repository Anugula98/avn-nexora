# Access control matrix

Roles and permissions as defined in `backend/accounts/rbac.py`, and what they open.

## Permissions per role

| Role | Permission | Two-step login required |
| --- | --- | --- |
| Super Admin, Admin | All 13 | Yes |
| Product Manager | `manage_product` | No |
| Inventory Manager | `manage_inventory` | No |
| Order Manager | `manage_order` | Yes |
| Quotation Manager | `manage_quotation` | Yes |
| Manufacturing Operator | `manage_manufacturing` | No |
| Finance | `manage_finance` | Yes |
| Support Agent | `manage_support` | Yes |
| Marketing | `manage_marketing` | No |
| Content Editor | `manage_content` | No |
| Customer | Only `browse_shop` | No |

All roles also hold `browse_shop`. Django superusers pass every check and need two-step login. `manage_user`, `view_auditlog` and `manage_featureflag` belong only to Super Admin and Admin.

## What each permission opens in the API

| Permission | Areas |
| --- | --- |
| `manage_user` | Users and roles |
| `view_auditlog` | Audit log |
| `manage_featureflag` | Feature flags |
| `manage_product` | Catalogue, compatibility, tax records, price lists, picture library (hidden API) |
| `manage_inventory` | Stock, warehouses, suppliers, supplier orders |
| `manage_order` | Orders, shipments, returns (approve), company accounts, message log |
| `manage_quotation` | Print quotes, print prices and options, personalised orders, all uploaded files |
| `manage_manufacturing` | Print jobs, printers, spools, quality checks |
| `manage_finance` | Payments, refunds, invoices, GST reports, returns (inspect and refund), sellers |
| `manage_support` | Tickets, service requests, articles |
| `manage_marketing` | Coupons |
| `manage_content` | Pages, banners, menus, blog, email templates |

The exact permission of each operation is in the [API catalogue](../07-api/API_CATALOG.md).

## Django admin

Screens accept a named permission for **reading** only where the code says so. The listed actions check their own permission.

| Screens | Who can open them |
| --- | --- |
| Orders, order lines, status history, returns | `manage_order` or `manage_finance` |
| Order addresses, sales channels | `manage_order` |
| Payments, payment events, refunds, differences, sellers | `manage_finance` |
| Print jobs | `manage_manufacturing` |
| **All others** | Superuser, or a person with Django's own table permission |

| Action | Permission |
| --- | --- |
| Create shipment, mark delivered, approve a return | `manage_order` |
| Retry a refund, inspect and refund a return | `manage_finance` |

## Own records

| Record | Customer | Guest | Company member |
| --- | --- | --- | --- |
| Order, invoice, return | Own | With email address or token | All of the company |
| 3D file, quote, personalised order | Own | 3D file in the same session | Own |
| Ticket, service request, warranty | Own | — | Own |
| Address, wishlist, cart | Own | Cart in the same session | Own |

Tests for all of this: `common/tests/test_permission_matrix.py`, `common/tests/test_access_by_role.py`.

## Known gaps

- One person can change stock by up to 10 units at a time (`STOCK_ADJUSTMENT_SELF_APPROVAL_LIMIT`), and can record opening stock or a stock count of any size. Every other larger change needs a second person ([PROD-104](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-104)).
- Statuses of orders, payments, returns, quotes, parcels, companies and tickets change only through actions that follow the rules, not by typing or CSV import.
