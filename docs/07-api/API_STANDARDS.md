# API standards

How the API behaves everywhere, and the rules for new routes. Where older routes differ, this page says so.

## Conventions

| Topic | Rule |
| --- | --- |
| Paths | Plural nouns, lower case, a slash at the end. Actions are a verb after the record: `/returns/<id>/approve/` |
| Staff routes | Under `/admin/`. Some modules put it later, such as `/quotations/admin/`; manufacturing has no `/admin/` at all |
| Version | In the path. A breaking change needs a new version; none has happened yet |
| Money | Text with two decimals, `"499.00"`, in INR. The field name ends in `_inr` |
| Time | ISO 8601 with time zone |
| IDs | Numbers for older records, UUIDs for files, quotes, companies and tickets. Customers use the order number, not the ID |
| Empty values | `""` for text and `null` for missing records |

## Lists

Paged lists answer with `count`, `next`, `previous` and `results`, 12 per page, and take `page`. Some lists return everything as an array. The page of each operation shows the form. Filters are query parameters; the shop sends them in the address.

## Changing data

- Send the header `X-CSRFToken` with every change when a session exists.
- Repeating a request is safe where money or stock is involved: payment start, webhook, checkout confirmation, refund and shipment.
- A changed price or stock answers 409 with the new values.

## Limits

| Route | Limit |
| --- | --- |
| Sign-up, send the email again, password reset | 5 a minute for one visitor |
| Sign-in | 5 a minute for one visitor and email address |
| Two-step code | 5 a minute for one account |
| Send the email again | Also 3 an hour for one email address |
| 3D files | 10 MB |
| Pictures, ticket files | 10 MB |

## Rules for a new route

1. Put the business rule in `services.py`. The view only reads input and writes output.
2. Give it `RBACPermission` with `required_permission`, or add it with a reason to the public list in `common/tests/test_permission_matrix.py`. Without one, every request is refused.
3. Give it request and response serializers, so that the schema describes it.
4. Add a line to `docs/_source/api_purposes.txt`.
5. Regenerate the schema, the types and these documents. The commands are in [build and release](../11-devops/BUILD_AND_RELEASE.md#generated-files).

Known gap: some older routes return free-form objects, so the schema cannot describe them. Their pages say so.
