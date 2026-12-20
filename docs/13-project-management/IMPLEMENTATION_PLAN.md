# Implementation plan

The way from today to the first customers, and the state of what is built. Findings are in [launch blockers](../PRODUCTION_LAUNCH_BLOCKERS.md).

## State of the product on 2026-12-17

| Area | State | Missing |
| --- | --- | --- |
| Accounts, sign-in, roles | Implemented | Roles in Django admin |
| Catalogue, search, comparison | Implemented | — |
| Cart, checkout, coupons | Implemented | Price lists, weight, exclusions of coupons |
| Payments, refunds | Implemented | Live use |
| Shipping, tracking | Implemented | Live use |
| Invoices, accounting export | Implemented | Review; shorter number |
| Returns | Implemented | Live use |
| Warranty | Partially implemented | Pages |
| Stock, warehouses | Implemented | Receiving supplier goods |
| Custom print with quotes | Implemented | — |
| Print production | Implemented | Connection to printers is not planned for launch |
| Label printing (ABMS) | Implemented and tested on Linux; not yet proven on Windows or real printers | Windows pilot by a person; signing key; flag `label_management` stays off until then |
| Personalised products | Partially implemented | Staff screens, price, payment |
| Company accounts | Partially implemented | Screens for quotes and purchase orders, stock |
| Support | Partially implemented | Agent screen, mail, deadline job |
| Content | Implemented | Policy texts |
| SMS | Not implemented | Decision |
| Operations | Partially implemented | Production, backups, alerts |

Single requirements with tests: [traceability matrix](../02-product/REQUIREMENTS_TRACEABILITY_MATRIX.md).

## Steps to launch

| Step | What | Needs | Who |
| --- | --- | --- | --- |
| 1 | Open accounts: mail, Cloudinary, Razorpay live, Delhivery live, Neon, domain, Sentry | Money, documents | Owner |
| 2 | Replace the old test key; add a worker to staging | — | Owner |
| 3 | Fix roles in Django admin; decide which services to hide at launch | — | Engineering, owner |
| 4 | Agree invoice number and tax questions | Accountant | Owner, engineering |
| 5 | Review the policy pages | Lawyer | Owner |
| 6 | Load test, outage and rollback on staging | 2 | Engineering |
| 7 | Create production | 1 | Owner, engineering |
| 8 | Seller, count, catalogue, weights, pages | 4, 5, 7 | Owner |
| 9 | Checks with real money and a real parcel | 7, 8 | Owner |
| 10 | Keyboard and screen reader | — | QA |
| 11 | Decision, then soft launch | All P0 and P1 | Owner |

```mermaid
flowchart LR
    S1[1 Accounts] --> S7[7 Production]
    S2[2 Staging worker] --> S6[6 Rehearsals]
    S3[3 Roles] --> S8[8 Content and stock]
    S4[4 Accountant] --> S8
    S5[5 Lawyer] --> S8
    S7 --> S8
    S8 --> S9[9 Live checks]
    S6 --> S11[11 Decision]
    S9 --> S11
    S10[10 Accessibility] --> S11
```

Earlier proposed dates (18 December 2026 to 8 January 2027) were never confirmed. Set new ones with the people who do the work. Steps 4 and 5 depend on outside professionals.

The detailed boxes, with commands and expected results, are in [production on Render](../11-devops/PRODUCTION_RENDER.md).
