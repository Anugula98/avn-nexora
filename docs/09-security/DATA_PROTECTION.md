# Data protection

Which personal data the system holds and how it is protected. The legal side is in [data privacy](../14-compliance/DATA_PRIVACY.md).

| Data | Where | Who can see it | Leaves the system to |
| --- | --- | --- | --- |
| Name, email address, phone | Account, order, ticket | Owner; staff for orders, support, users | Mail provider, courier, Razorpay |
| Delivery address | Address book, order | Owner; order staff | Courier |
| Password | Account, only as a hash | Nobody | — |
| Two-step secret | Account | Nobody through the API | — |
| Card or bank data | **Not held** | — | Entered at Razorpay |
| Payment ID and status | Payments | Finance | — |
| 3D files, photos | Private storage | Owner; staff for quotes or support | Cloudinary, when set up |
| Company details, GSTIN | Company record, invoice | Members, staff | — |
| Internet address, browser | Audit log | Admins | — |
| Seller's bank details | Seller record | Finance | Printed on invoices |

## In transit

TLS everywhere in production. The API answers plain HTTP with a redirect, and browsers are told to use HTTPS for a year.

## At rest

- Encryption of the database, its backups and Cloudinary is up to the hosts. It was **not checked**.
- The two-step secret and the courier's data are not encrypted separately in the database.
- Backups made by hand go to `backups/`, which git ignores.

## Links to private files

Signed, valid for about 5 minutes, and only given to people who may see the file. Never let a web server publish `MEDIA_ROOT` or the private folder.

## What stays out

- **Logs:** no passwords, tokens or card data. Checked with `scripts/ops/secret_scan.py` on 2026-12-14.
- **Sentry:** no bodies, cookies, headers, query strings or variables. The shop also sends no clicks or page addresses, only the kind of page (`/orders`), and removes email addresses from messages.
- **Events and metrics:** only IDs, amounts and statuses.

## Repository

The repository is public. Keep real names, addresses, phone numbers and keys out of it. Private data files belong in `data/private/`, which git ignores.

## Gaps

- No export or deletion of an account by the customer ([PROD-091](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-091))
- No cleanup of old guest data ([PROD-095](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-095))
