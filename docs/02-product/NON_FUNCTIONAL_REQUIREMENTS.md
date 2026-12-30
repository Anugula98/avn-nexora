# Non-functional requirements

How well the system must work. "Evidence" says what was measured, where and when. Figures from a developer PC do not prove production.

| ID | Area | Requirement | Evidence | Status |
| --- | --- | --- | --- | --- |
| NFR-001 | Speed | Browsing and search answer within 300 ms for 95% of requests, the cart within 400 ms, checkout within 500 ms | 2026-12-11, Windows development server, 20 users: median about 0.9 s. 2026-12-29, live server, 50 visitors: product list 71 ms, cart 201 ms | Met for browsing and the cart; search and checkout not measured there ([PROD-013](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-013)) |
| NFR-002 | Speed | Fewer than 1% of requests fail under normal load | Same run: no failures at 10.7 requests a second. 2026-12-29, live server: none in 7,291 requests | Met; checkout not measured there |
| NFR-003 | Speed | Lighthouse performance on phones at least 85 for home, category and product | 2026-12-14: 90, 85, 90 (lab) | Met in the lab |
| NFR-004 | Accessibility | WCAG 2.1 AA rules that tools can check; Lighthouse accessibility at least 90 | 2026-12-14: axe found nothing on 25 pages in both themes; Lighthouse 100 | Met by tools; manual check open ([PROD-014](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-014)) |
| NFR-005 | Browsers | Current Chrome, Firefox and Safari on desktop, tablet and phone | CI runs Chromium, Firefox and WebKit | Met; sign-in on the live shop checked in Safari and Firefox 2026-12-30 ([PROD-031](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-031)) |
| NFR-006 | Reliability | No outside call waits longer than 10 seconds (payment, courier, mail) or 30 seconds (Cloudinary) | Automated tests. Until 2026-12-29 a customer waited up to 30 seconds for a silent courier, because it was asked three times | Met |
| NFR-007 | Reliability | When a provider fails, browsing keeps working and no order is lost | Local drills 2026-12-14: PASS; database, queue and payments on the live server 2026-12-29 and 2026-12-30: PASS | Met ([PROD-009](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-009)) |
| NFR-008 | Reliability | Doing the same request twice never pays, refunds or ships twice | Automated tests, also with simultaneous requests | Met |
| NFR-009 | Recovery | At most 15 minutes of data lost; working again within 1 hour | Restore of demo data took 60 seconds. No scheduled backup exists | Not met ([PROD-008](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-008)) |
| NFR-010 | Recovery | A bad release can be undone | Local rehearsal: 17 seconds | Met locally; Render open ([PROD-010](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-010)) |
| NFR-011 | Security | Every API operation refuses by default; each public one is listed with a reason | Test over every route | Met |
| NFR-012 | Security | Staff with sensitive roles use two-step login | Automated tests | Met |
| NFR-013 | Security | No known high or critical vulnerability with a fix in packages or images | 2026-12-17: `npm audit` 0, `pip-audit` none. Images are checked in CI | Met; 47 findings without a fix need the owner's approval |
| NFR-014 | Privacy | Logs, error reports and metrics hold no passwords, card data or personal data | Scan of 7,638 log lines and 645 columns, 2026-12-14 | Met |
| NFR-015 | Privacy | Customer files open only with permission and an expiring link | Automated tests | Met |
| NFR-016 | Monitoring | Every critical failure raises an alert that reaches a person | Sentry mails the owner about errors and outages of the API, a worker, the database, the queue and the payments, each seen on the live server by 2026-12-30 | Met ([PROD-009](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-009)) |
| NFR-017 | Correctness | Money uses decimals and rounds half up; totals are checked by the database | Automated tests | Met |
| NFR-018 | Maintainability | Types, lint and at least 80% backend test coverage in CI | `--cov-fail-under=80` in `backend/pyproject.toml` | Met; four modules are not counted ([technical debt](../13-project-management/TECHNICAL_DEBT.md)) |
| NFR-019 | Scale | Two copies of the API can run side by side | Sessions, cache and limits are in Redis and PostgreSQL | Built; not tested with several copies |
| NFR-020 | Language | Shop texts in English, amounts in INR, times in Indian time | — | Met |

Security requirements in detail: [security requirements](../09-security/SECURITY_REQUIREMENTS.md).
