# Data privacy

What we collect, why, and what customers can ask for. The technical protection is in [data protection](../09-security/DATA_PROTECTION.md).

## What and why

| Data | Why | Given to |
| --- | --- | --- |
| Name, email address, phone | Account, order, contact | Mail provider, courier, Razorpay |
| Address | Delivery, invoice, GST by state | Courier |
| Order and payment history | Contract, law | Accountant, as export |
| 3D files, pictures | Print and personalisation | Cloudinary |
| Messages to support | Help | — |
| Internet address, browser | Protection against misuse | — |

The shop uses cookies only for sign-in, cart and security. No advertising or analytics script is built in.

## Requests of customers

| Request | Today |
| --- | --- |
| See my data | Most of it is visible in the account. A full copy: engineering by hand |
| Correct it | Profile and addresses in the account |
| Delete my account | No function ([PROD-091](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-091)). Staff can switch the account off. Invoices and orders must stay for the law |
| Delete my file | By itself after about 30 days |

Check who asks before you answer. Write down the request and the date.

## When data was exposed

1. Close the hole; keep the logs.
2. Find out whose data, which data, since when. Use the audit log.
3. Tell the owner at once. The owner decides with a lawyer whom to inform and by when.
4. Tell the affected people in plain words.

## Open points for the lawyer

- Text of the privacy page, with the providers and their countries
- How long to keep what: [retention policy](RETENTION_POLICY.md)
- Contact for complaints
- Children: the shop does not ask for an age
