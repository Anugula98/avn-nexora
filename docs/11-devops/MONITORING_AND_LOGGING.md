# Monitoring and logging

How to see that the system works, and what each alert means.

## Logs

- One JSON line per entry on standard output, with time, level, logger and message, and where known the request, path and status. On Render: service → *Logs*.
- `LOG_LEVEL` sets the detail. Use `DEBUG` only for a short time.
- Never log passwords, keys, card data or full addresses. `python scripts/ops/secret_scan.py` searches logs and database.

## Health, metrics and alerts

- **`/healthz`:** process liveness; always 200 while the process runs.
- **`/readyz`:** checks PostgreSQL and the cache. Answers 503 with the failing check named.
  - F4 fixed two problems. With `ATOMIC_REQUESTS` it raised instead of answering 503, and with no connect timeout one probe took 4 min 23 s when the database was unreachable.
  - Measured in F4 against an unreachable database: answered 503 in 10.2 s (two addresses × 5 s).
- **`/metrics`:** Prometheus text format, requires `Authorization: Bearer $METRICS_TOKEN`, and off
  without that setting. nginx answers 404 for it (A4); Prometheus reads `backend:8000/metrics` inside
  the network. On Render the API host is public, so there the token is the only protection.
  Checked 2026-12-14: staging answers 404 on both hosts.
- **Alert rules:** `infrastructure/observability/prometheus-alerts.yml`, each with the first thing to
  do. `prometheus-alerts.test.yml` proves which alert fires for which failure; CI runs both with
  `promtool`.
- **No Alertmanager routing exists, so these alerts reach nobody yet** (Sentry mails outages of the API instead, [PROD-011](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-011)).
- **Sentry:** set `SENTRY_DSN` (and `SENTRY_ENVIRONMENT`, for example `staging`). Before A4 the package
  was not installed and the setting was ignored without a word. Request bodies, cookies, headers,
  query strings, variables and job arguments are never sent, and email addresses in messages are
  masked (`config/sentry.py`). Errors in the log are reported too, ordinary log lines are not. From
  the start until 2026-12-30 it was the other way round: the installed version of Sentry reports no
  log errors unless told to, so none of the messages below reached anybody. Live
  since 2026-12-26, with alerts by email. The shop reports too: the tag `part` says `browser` or
  `shop server`, and `page` says where (`frontend/src/lib/reportError.ts`).

- **Payments, through Sentry:** `backend/common/alarms.py` reports what a customer only sees as "please try again".

| Message in Sentry | First thing to do | At most |
| --- | --- | --- |
| Razorpay does not answer | Look at Razorpay's status page. Orders are saved, and customers can pay later | once an hour |
| The courier does not answer | Look at Delhivery's status. Customers can go on buying and pay our own delivery price | once an hour |
| Razorpay refuses the shop's keys, or the keys are missing | Compare the keys in `.env` with the Razorpay dashboard: test and live keys do not mix | once an hour |
| Several payment or shipping webhooks were refused (3 in an hour) | Compare the webhook secret. If it is right, someone is sending false messages; they have no effect | once a day |
| A payment or refund differs from Razorpay | Django admin, *Reconciliation mismatchs*: settle it with Razorpay, then tick *resolved*. `not_found` is a payment that this Razorpay account does not know, such as one made with the test keys | once a day |

The rules below need Prometheus, which does not run on the Oracle server.

| Failure | Alert |
| --- | --- |
| API or PostgreSQL down | `BackendReadinessDown` |
| Redis down | `CeleryBrokerUnreachable` |
| Worker or scheduler stopped | `WorkerStopped`, `CeleryQueueBacklog`, `StockCheckNotRunning` |
| Payment provider does not answer | `PaymentProviderErrors` |
| Many failed payments | `PaymentFailureSpike` |
| Webhooks refused, or stored but not processed | `WebhooksRejected`, `PaymentWebhooksStuck` |
| Many server errors | `ServerErrors` |
| Stock or payment differences | `StockMismatch`, `PaymentMismatch` |
| Paid order without an invoice | `PaidOrderWithoutInvoice` |
| Label printing on without a signing key (`avn.W007`) | `LabelSigningKeyMissing` |
| Thermal print orders not picked up, never reported back, or failing | `LabelPrintOrdersWaiting`, `LabelPrintOrdersStuck`, `LabelPrintFailures` |

Server errors, provider errors and refused webhooks are counted in Redis, so they are not counted
while Redis itself is down.

### What customers see in an outage

Measured 2026-12-14 in a browser with `scripts/ops/drill_stack.py` and
`frontend/e2e/ops/outage_drill.mjs`: each part was really stopped, with an order waiting at the payment
step. Demo data, fake payment provider, Windows. Report:
[`a4_evidence/outage_drill_report.json`](../a4_evidence/outage_drill_report.json).

| Stopped | The customer sees | The waiting order |
| --- | --- | --- |
| PostgreSQL | The home page stays. Shop: "The catalog is temporarily unavailable." Checkout and payment: "The shop is temporarily unavailable. Please try again in a few minutes." | Paid on the second try, once the database was back |
| Redis | Everything works, but slowly (each step up to 14 s on Windows). Confirmation emails queued in that time are lost | Paid at once. The invoice follows within 10 minutes of Redis and the worker running |
| Payment provider | Browsing works. Confirming a new order: "The order was saved. Retry to reopen payment." | Not affected |
| Mail server (tested 2026-12-15) | Sign-up: "We could not send the confirmation email, so no account was created. Please try again in a few minutes." Password reset: the usual answer, but no mail; the error is in the log | Not affected. Order emails are retried 3 times |
| Worker | Nothing. Invoices and emails wait | Paid at once; the invoice came when the worker was back |

Fixed in A4: without Redis a payment hung for 64 seconds and was not recorded; a shop with its
database down said "No matching products"; jobs lost with Redis were never made up for.

## Scheduled jobs in the admin

Django admin, *Scheduled jobs*, lists every background job with its times, last start, result and next start. An admin can change the time: every so many minutes, once a day, or a cron line, in Indian time. The scheduler follows within a minute.

- **Limits:** each job has a longest wait, and most cannot be switched off (`JOBS` in `backend/common/scheduled_jobs.py`). The two signs of life cannot be changed.
- **Normal times** are in `CELERY_BEAT_SCHEDULE`. *Normal time* in the admin goes back to them. A new job there gets its row with the next migrate.
- **Database down:** the scheduler (`backend/common/beat.py`) goes on with the times it knows.
- **Deploy during a daily job's time:** the job runs once, right after the deploy.
- **Old jobs of a stopped worker:** *Last start* moves on while *Last end* stands still.

## Is a worker still alive?

Every 5 minutes the scheduler (`celery_beat`) starts two small jobs (`common/tasks.py`):

- `file_worker_alive_task` runs on `analysis_worker` and notes the time in Redis. That worker has no way out to the internet.
- `report_alive_task` runs on `celery_worker` and tells the Sentry monitor `workers` that all is well.

| What Sentry mails | What stopped | First thing to do |
| --- | --- | --- |
| A missed check-in of `workers`, 10 to 15 minutes after the stop | The scheduler, `celery_worker` or Redis | `dc ps`, then `dc logs --tail 50 celery_beat celery_worker redis` |
| *The 3D file worker (analysis_worker) gives no sign of life*, after 20 to 25 minutes | `analysis_worker`, or its queue is very long | `dc logs --tail 50 analysis_worker` |

A missing backup is reported the same way: `scripts/vps/backup.sh` notes each success (`manage.py note_backup`), and `report_alive_task` logs *No backup has succeeded for more than 30 hours* once a day, which Sentry mails. Look in `/var/backups/avn/backup.log`. The first note comes with the first backup after the deploy of this version.

The monitor appears in Sentry with the first sign of life. The free plan includes one such monitor, so do not add a second one. Without `SENTRY_DSN` nothing is sent.

## What is missing

Sentry mails the owner about errors, and about an outage after 3 failed checks of `https://api.avnnexora.com/readyz`, one a minute ([PROD-011](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-011)). A stopped worker or scheduler is reported as described above, tested on the live server on 2026-12-29 ([PROD-009](../PRODUCTION_LAUNCH_BLOCKERS.md#prod-009)).
