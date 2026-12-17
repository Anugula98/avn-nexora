# API authorization

Who may call what. The [catalogue](API_CATALOG.md) shows the access of every operation.

## Order of checks

```mermaid
flowchart TD
    A[Request] --> B{Route behind a flag that is off?}
    B -- Yes --> C[404]
    B -- No --> D{Public route?}
    D -- Yes --> H
    D -- No --> E{Signed in?}
    E -- No --> F[403]
    E -- Yes --> G{Named permission needed and held?}
    G -- Missing --> F
    G -- Fine --> H{Is it the person's own record?}
    H -- No --> I[404 or 403]
    H -- Yes --> J[Service applies the business rules]
```

## Kinds of access

| In the catalogue | Meaning |
| --- | --- |
| Public | No sign-in. Some check the owner inside, for example orders |
| Signed in | Any account. The service returns only the person's own records |
| Staff: `accounts.…` | The role must hold this permission |
| Flag | Answers 404 while the flag is off |

## Named permissions

`manage_user`, `view_auditlog`, `manage_featureflag`, `manage_product`, `manage_inventory`, `manage_order`, `manage_quotation`, `manage_manufacturing`, `manage_finance`, `manage_support`, `manage_marketing`, `manage_content` and `browse_shop`, all in the app `accounts`. Which role holds which is in the [access control matrix](../09-security/ACCESS_CONTROL_MATRIX.md).

A staff route without a named permission refuses everybody. So a forgotten permission cannot open a route.

## Own records

- **Orders, invoices, returns, quotes, files, tickets:** the owner, or staff with the permission.
- **Guests:** order number with email address or lookup token.
- **Companies:** members see all orders of their company.

Tests try every route as a visitor, a customer, each staff role, and as a stranger on one customer's records: `common/tests/test_permission_matrix.py` and `common/tests/test_access_by_role.py`.
