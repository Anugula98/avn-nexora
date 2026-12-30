# Platform services

`common` · Implemented

## Business purpose

Shared parts: feature flags, health checks, start-up checks, admin import and export, rate limits.

## Design

Shared building blocks without business rules of their own: feature flags with a cache, start-up checks, health and metrics endpoints, CSV and Excel import for the admin, upload checks, rate limits, signed links to private files, and guards that read the source code for unsafe locking and transactions.

## Features

- Feature flags
- `/healthz`, `/readyz`, `/metrics`
- Start-up checks `avn.E001` to `avn.W006`
- Failed job records
- Daily check for IDs that point to nothing
- Search boxes for every link to another record in Django admin (`common/admin_search.py`); the search also answers whoever may edit the link
- CSV import in admin: a link may name the record by code, SKU, slug or name; a row with a known code updates it; many-to-many lists are codes joined by `|`
- The admin home is the seller portal: seller and bank status (finance), stock per godown (stock and product staff), orders to ship (order staff), quick links

## Rules

- While `ordering_paused` is on, the API refuses new orders and new payments with 503 (`common/ordering.py`), except from signed-in staff. A payment already made still reaches its order.
- Production refuses to start without a virus scanner, working file storage, a courier login and a mail server.

## Screens

Django admin: *Feature flags*, *Dead letter tasks*, and the dashboard.

## Permissions

`accounts.manage_featureflag`.

## Processes

Supports all processes.

## Integrations

Cloudinary, Redis, Prometheus.

## Testing

The largest set: permission matrix over every route, access by role, outages, database settings, schedule, transactions and response shapes.

## Known limitations

- SMS cannot be sent yet, so the flag `sms_notifications` has no useful effect ([PROD-018](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-018)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-001 | [`common.FeatureFlag`](../../06-database/tables/common.md#db-001--commonfeatureflag) | Switches for optional features, changed by staff without a release |
| DB-002 | [`common.DeadLetterTask`](../../06-database/tables/common.md#db-002--commondeadlettertask) | Background jobs that failed for good, so that nothing is lost without a trace |
| DB-179 | [`common.ScheduledJob`](../../06-database/tables/common.md#db-179--commonscheduledjob) | When each background job runs, as staff set it, and how its last run ended |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `clean_state` | `common/addresses.py` | The official state name for a name or GST code. GST depends on it, so a typo is an error. |
| `clean_delivery_address` | `common/addresses.py` | Trim every value and check the PIN code and state. |
| `extra_filters` | `common/admin_filters.py` | — |
| `use_filters` | `common/admin_filters.py` | — |
| `linked_fields` | `common/admin_links.py` | Columns of ``model`` that hold a record number, with the table each one points to. |
| `natural_key` | `common/admin_mixins.py` | The first unique field of ``model`` among ``keys``, or ``""``. |
| `resolve_link` | `common/admin_mixins.py` | The primary key of the record a CSV cell names: by its code, SKU, slug or name. |
| `show_unconnected_price_screens` | `common/admin_ops.py` | Price lists, tiers and tax mappings: the checkout does not read them yet (PROD-093). |
| `default_search_fields` | `common/admin_search.py` | Name, code and similar text fields of ``model``; the record number when it has none. |
| `may_edit_link` | `common/admin_search.py` | Whether ``request.user`` may fill in links on ``model``: on its screen or in an inline. |
| `use_search_boxes` | `common/admin_search.py` | — |
| `report` | `common/alarms.py` | — |
| `payment_provider_failed` | `common/alarms.py` | Razorpay did not answer or refused the shop; without ``error`` its keys are missing. |
| `webhook_refused` | `common/alarms.py` | A message with a wrong signature or token: a false one, or the shop has the wrong secret. |
| `check_malware_scanning` | `common/checks.py` | Uploads must be scanned where REQUIRE_MALWARE_SCAN is set (production settings). |
| `check_cloudinary` | `common/checks.py` | Half-set or unreadable credentials stop uploads; none means files on this disk. |
| `check_email` | `common/checks.py` | A new customer can sign in only after opening the link in the first email. |
| `check_client_ip` | `common/checks.py` | Behind a proxy, visitors are told apart only with these settings (launch gate L-61). |
| `check_payment_keys` | `common/checks.py` | With test keys a published test card "pays": the order becomes Paid without any money. |
| `check_webhook_secret` | `common/checks.py` | Without it every payment message from Razorpay is refused. |
| `check_courier` | `common/checks.py` | Production ships with a real courier, or not at all (launch gate L-56). |
| `is_cloudinary_configured` | `common/cloudinary_storage.py` | Return True if Cloudinary credentials are configured in Django settings. |
| `cloudinary_url_is_usable` | `common/cloudinary_storage.py` | True for cloudinary://&lt;key>:&lt;secret>@&lt;cloud name>, without quotes, brackets or spaces. |
| `configure_cloudinary` | `common/cloudinary_storage.py` | Configure the Cloudinary SDK from Django settings. |
| `catalog_image_url` | `common/cloudinary_storage.py` | — |
| `get_allowed_cloudinary_domains` | `common/cloudinary_storage.py` | Return normalized allowed Cloudinary hostnames from settings. |
| `editorial_image_sources` | `common/cloudinary_storage.py` | Resize public, versioned Cloudinary images using bounded rendition sizes. |
| `resized_image_url` | `common/cloudinary_storage.py` | A resized copy of a Cloudinary image address, or "" when Cloudinary does not host it. |
| `count` | `common/counters.py` | — |
| `read_all` | `common/counters.py` | Every count, in one call: during a Redis outage each call costs a timeout. |
| `seller_panels` | `common/dashboard.py` | The seller portal on the admin home: each card only for the roles that use it. |
| `attention_items` | `common/dashboard.py` | Work that waits, for the roles that do it. Each number is the length of the linked list. |
| `dashboard_callback` | `common/dashboard.py` | Populate live operational KPIs and recent AuditLog activity for the Unfold admin home. |
| `non_negative` | `common/db_constraints.py` | value >= 0 for each field. |
| `positive` | `common/db_constraints.py` | value > 0 for each field. |
| `percent` | `common/db_constraints.py` | 0 &lt;= value &lt;= 100 for each field. |
| `lte` | `common/db_constraints.py` | lower &lt;= upper (passes when either side is NULL). |
| `api_exception_handler` | `common/exceptions.py` | As DRF's, plus a readable 503 when the database cannot be reached (it was a bare 500). |
| `is_enabled` | `common/flags.py` | Return whether a feature flag is enabled, using Redis/Django cache. |
| `set_flag` | `common/flags.py` | Create or update a feature flag and refresh the cache. |
| `invalidate_flag_cache` | `common/flags.py` | Evict a cached feature flag. |
| `list_flags` | `common/flags.py` | Return all feature flags as serializable dicts. |
| `flag_required` | `common/flags.py` | Return a permission class gating a view on feature flag ``name``. |
| `find_soft_link_orphans` | `common/integrity.py` | Return one entry per soft link that has dangling rows. |
| `report_soft_link_orphans` | `common/integrity.py` | — |
| `find_violations_in_source` | `common/lockguard.py` | — |
| `scan_project` | `common/lockguard.py` | — |
| `get_media_service` | `common/media_service.py` | Get or create the global media service instance. |
| `broker_queue_depths` | `common/metrics.py` | Messages waiting in each Celery queue, or None when the broker cannot be read. |
| `prometheus_metrics_view` | `common/metrics.py` | Expose Prometheus text-format metrics for orders, payments, queue depth, and SLAs. |
| `int_to_fk_state` | `common/migration_utils.py` | Replace an integer ``&lt;x>_id`` field by a relation in migration state only. |
| `drop_positive_check` | `common/migration_utils.py` | Drop PostgreSQL CHECK (column >= 0) left behind by PositiveBigIntegerField. |
| `assert_no_orphans` | `common/migration_utils.py` | Fail the migration (listing up to 50 rows per reference) if any orphan exists. |
| `find_violations` | `common/migration_utils.py` | Return primary keys (or duplicate key tuples) violating ``constraint``. |
| `precheck_constraints` | `common/migration_utils.py` | Fail before AddConstraint if existing rows would violate any listed constraint. |
| `with_precheck` | `common/migration_utils.py` | Insert a precheck covering every AddConstraint, just before the first of them. |
| `mark_response_fields_required` | `common/openapi.py` | Mark every readable property of a *response* component as required. |
| `ordering_paused` | `common/ordering.py` | Whether this visitor cannot order. Staff still can, to try a payment before reopening. |
| `refuse_while_paused` | `common/ordering.py` | Call first in every view where a customer places an order or starts a payment. |
| `sum_cap_trigger` | `common/pg_triggers.py` | `exclude=(column, value)` leaves child rows with that value out of the sum. |
| `existing_sum_violations` | `common/pg_triggers.py` | — |
| `private_file_link` | `common/private_files.py` | — |
| `check_private_file_token` | `common/private_files.py` | — |
| `private_file_response` | `common/private_files.py` | — |
| `public_address` | `common/public_web.py` | The address of a server on the internet; refuses our own network (SSRF). |
| `enqueue` | `common/queueing.py` | Queue ``task`` once the transaction has committed, so the worker sees the saved rows. |
| `get_client_ip` | `common/ratelimit.py` | The visitor's address, from a source the visitor cannot write (docs/SECURITY.md). |
| `is_rate_limited` | `common/ratelimit.py` | Increment a fixed-window counter in cache and return True if limit is exceeded. |
| `info` | `common/scheduled_jobs.py` | — |
| `normal_schedule` | `common/scheduled_jobs.py` | The time from the code. |
| `parse_cron` | `common/scheduled_jobs.py` | ``minute hour day month weekday``. Raises ValueError with words for staff. |
| `longest_wait` | `common/scheduled_jobs.py` | The longest time between two runs, in minutes. |
| `shortest_wait` | `common/scheduled_jobs.py` | The shortest time between two runs, in minutes. |
| `in_words` | `common/scheduled_jobs.py` | — |
| `next_run` | `common/scheduled_jobs.py` | When it runs next, after ``last``; a time that has passed means: at once. |
| `ensure_rows` | `common/scheduled_jobs.py` | After each migrate: one row per job of the code, none for a job that is gone. |
| `forget_flag` | `common/signals.py` | A flag changed in Django admin works at once, not when its cached value expires. |
| `record_dead_letter_task` | `common/tasks.py` | — |
| `check_soft_link_orphans_task` | `common/tasks.py` | Daily integrity sweep over cross-app integer references (see common.integrity). |
| `file_worker_alive_task` | `common/tasks.py` | Runs on the 3D file worker, which has no way out to the internet. |
| `report_alive_task` | `common/tasks.py` | Every 5 minutes: tells Sentry that the scheduler, the queue and both workers work. |
| `make_variant` | `common/testing.py` | — |
| `give_stock` | `common/testing.py` | Put stock of a variant into a warehouse of its own. |
| `make_order` | `common/testing.py` | — |
| `png_file` | `common/testing.py` | An upload that is a real picture; the upload checks refuse anything else. |
| `pdf_text` | `common/testing.py` | The words of a PDF, as a reader finds them. |
| `set_transaction_mode` | `common/testing_modes.py` | Switch ATOMIC_REQUESTS for one test. Threads share this dict, so they follow it too. |
| `find_unguarded_integrity_errors` | `common/transactionguard.py` | — |
| `find_unguarded_audit_writes` | `common/transactionguard.py` | — |
| `scan_project` | `common/transactionguard.py` | — |
| `read_upload` | `common/upload_checks.py` | The whole file, without reading more than the limit into memory. |
| `check_picture` | `common/upload_checks.py` | Return (content, extension) of a real JPEG, PNG, WebP or AVIF picture. |
| `check_pdf` | `common/upload_checks.py` | — |
| `is_private_folder` | `common/upload_checks.py` | — |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `file-worker-alive` | `common.tasks.file_worker_alive_task` | every 300 s |
| `report-alive` | `common.tasks.report_alive_task` | every 300 s |
| `check-soft-link-orphans` | `common.tasks.check_soft_link_orphans_task` | daily at 04:10 (Indian time) |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-148](../../07-api/api-modules/docs.md#api-148--get-apidocs) | GET `/api/docs/` | Public |
| [API-299](../../07-api/api-modules/schema.md#api-299--get-apischema) | GET `/api/schema/` | Public |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| feature flags | — |
| dead letter tasks | — |
| scheduled jobs | — |

### Commands

`python manage.py note_backup`, `python manage.py repair_cloudinary_urls`, `python manage.py schema_precheck`, `python manage.py seed_e2e`.

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [catalog](catalog.md), [checkout](checkout.md), [events](events.md), [integrations](integrations.md), [inventory](inventory.md), [labelprint](labelprint.md), [labels](labels.md), [manufacturing](manufacturing.md), [media_master](media_master.md), [orders](orders.md), [payments](payments.md), [pricing](pricing.md), [support](support.md), [tax](tax.md)
- **Used by:** [accounting](accounting.md), [accounts](accounts.md), [audit](audit.md), [b2b](b2b.md), [cart](cart.md), [catalog](catalog.md), [checkout](checkout.md), [cms](cms.md), [editorial](editorial.md), [integrations](integrations.md), [inventory](inventory.md), [invoices](invoices.md), [labelprint](labelprint.md), [labels](labels.md), [manufacturing](manufacturing.md), [media_master](media_master.md), [notifications](notifications.md), [orders](orders.md), [payments](payments.md), [pricing](pricing.md), [printing](printing.md), [promotions](promotions.md), [quotations](quotations.md), [returns](returns.md), [reviews](reviews.md), [shipping](shipping.md), [support](support.md), [tax](tax.md)
- **Tests** in `backend/common/tests/`: `test_access_by_role.py`, `test_admin_filters.py`, `test_admin_mixins.py`, `test_admin_permissions.py`, `test_admin_search.py`, `test_admin_site_link.py`, `test_api_docs_setting.py`, `test_beat_schedule.py`, `test_client_ip.py`, `test_common.py`, `test_database_settings.py`, `test_f1_schema_integrity.py`, `test_f1_scope_flags.py`, `test_flag_list.py`, `test_hosting_settings.py`, `test_import_skips_template_example.py`, `test_import_templates_match.py`, `test_lock_pattern_guard.py`, `test_locked_statuses.py`, `test_mail_settings.py`, `test_media_service.py`, `test_observability_phase6d.py`, `test_openapi_schema_portable.py`, `test_ordering_paused.py`, `test_outages.py`, `test_performance_reliability_phase6c.py`, `test_permission_matrix.py`, `test_private_files.py`, `test_production_cookies.py`, `test_production_redirect.py`, `test_repair_command.py`, `test_response_contract.py`, `test_scheduled_jobs.py`, `test_seller_dashboard.py`, `test_starter_imports.py`, `test_state_list.py`, `test_transaction_guard.py`, `test_unconnected_price_screens.py`, `test_webhook_secret_check.py`, `test_workers_alive.py`

<!-- generated:end -->
