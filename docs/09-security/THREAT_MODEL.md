# Threat model

What could be attacked, how, and what stands against it. Made from the code and earlier findings on 2026-12-17. It was a desk review, not a penetration test; none has been done.

## What is worth protecting

Money and refunds, customer addresses, customer 3D files, staff accounts, stock and prices.

## Borders

```mermaid
flowchart LR
    subgraph Internet
        V[Visitor]
        H[Attacker]
        Z[Razorpay, courier, mail provider]
    end
    subgraph Public servers
        W[Shop]
        A[API and admin]
    end
    subgraph Private
        K[Worker]
        C[Scanner]
        R[(Redis)]
    end
    P[(Database at Neon)]
    V --> W --> A
    V --> A
    H --> W
    H --> A
    Z -->|signed messages| A
    A --> P
    A --> R
    K --> P
    K --> C
```

## Threats

| Threat | Against it | What is left |
| --- | --- | --- |
| Guess or reuse a password | Limits, password rules, two-step login for staff | Customers have no forced second step |
| Take over a new staff account before its owner | Fresh password, set up at once | Whoever signs in first chooses the phone |
| Read another person's order or file | Owner check in services, tests for every route | A new route without a test entry fails CI |
| Pretend that an order was paid | Signature, and the payment is read at Razorpay | Webhook check falls back to the key secret when its own is missing ([PROD-088](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-088)) |
| Refund twice, or more than paid | Locks, repeat keys, database triggers | — |
| Change prices or totals in the browser | All amounts are worked out on the server | — |
| Company sets its own prices | Conversion checks agreed prices | — |
| Harmful 3D file | Size, type, scan, time and memory limits | The check runs in the normal worker on Render, not in an isolated one |
| Flood with requests | Limits on sign-in routes, 3D file size | No general limit on other routes on Render; nginx limits exist only in compose |
| Forge the visitor address | Only trusted headers | Not yet checked on Render ([PROD-061](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-061)) |
| Script in content (XSS) | React escapes, rich text as plain text, link checks | A content security policy is sent in report-only mode; it does not block yet ([PROD-103](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-103)) |
| Request from another site (CSRF) | Token on every change | Cookies are `SameSite=None` in production ([PROD-102](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-102)) |
| Stolen staff session | Secure cookies | No list of open sessions |
| Dishonest staff member | Named permissions, audit log | No second person for refunds or stock |
| Leaked key | Keys only in the environment | Test key in git history, its secret expired 2026-12-30 ([PROD-024](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-024)) |
| Forged support email | Shared secret | Sender is not compared with the ticket's customer ([PROD-105](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-105)) |
| Broken library | Audits in CI | No lock file for Python ([PROD-090](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-090)) |

## Review

Go through this page when a route for outsiders, a new provider or a new kind of upload is added, and once a year.
