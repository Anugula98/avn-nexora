# Project roadmap

Phases of the project and their state. What the product should offer later is in the [product roadmap](../02-product/PRODUCT_ROADMAP.md).

| Phase | Content | State |
| --- | --- | --- |
| Phases 0 to 6 | Base, shop, custom print, production, companies, support, hardening | Built before December 2026's F phases |
| F1 | One stock system, real links between money tables | Done 2026-12-10 |
| F2 | Typed API, shop tests | Done 2026-12-10 |
| F3 | Browser journeys, accessibility, speed | Done 2026-12-11 |
| F4 | Operations, security, launch gate | Done 2026-12-11 |
| PF | Repeated payment messages, transactions, CI | Done 2026-12-13 |
| Phase A (A1 to A6) | Seller, sales channel, ledger check, events, accounting export, files, operations, security pass, owner's list | Built and tested; outside parts open |
| Launch fixes | Courier, email, limits, GST switch, retention, delivery areas | Done 2026-12-15 and 2026-12-16 |
| Redesign | Design system and all shop pages | Latest work on branch `account-pages`, 2026-12-17 |
| Documentation | This structure, generated references, blocker register | 2026-12-17 |
| ABMS labels (L1 to L3e) | Labels, barcodes, Label Studio, print queue, Windows print agent; branch `feature/abms-labels`, 2026-12-20 ([tracker](../abms/IMPLEMENTATION_TRACKER.md)) | Implemented and tested on Linux; not yet proven on Windows or real printers |
| **Launch** | [Implementation plan](IMPLEMENTATION_PLAN.md) | **Not started: NO-GO** |
| Soft launch | 4 to 6 weeks with few customers | After the launch decision |
| Phase B, Phase C | Named in the old plan, without details here | Not started |

Reports of the finished phases are in the [archive](../archive/2026-12-17/README.md).

## Gate after the soft launch

4 to 6 weeks without an unexplained difference in money or stock and without an open critical or high defect; a written summary of use. Then decide on Phase B.

## Not before that

Shop counter (POS), offline use, stock counts in cycles, marketplaces, several sellers. Their flags, where they exist, stay off.
