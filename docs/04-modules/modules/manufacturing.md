# Manufacturing

`manufacturing` · Implemented with manual entry; there is no connection to printers

## Business purpose

Printers, spools, print jobs, quality checks and packing.

## Design

Print jobs are created when a quote is paid or a personalised order is approved. Operators record each step; a connector class is the place where a printer connection could be added later.

## Features

- Printers with size and materials
- Maintenance reminders
- Spools with remaining weight
- Assignment
- Start, pause, complete, fail
- Quality check
- Reprint
- Packing
- Actual cost and margin
- Dashboard

## Rules

- A job goes only to a printer that fits the part and the material ([BR-R26](../../01-business/BUSINESS_RULES.md)).
- A failed quality check creates a reprint ([BR-R27](../../01-business/BUSINESS_RULES.md)).
- A cancelled order stops jobs that have not started; staff decide about the others.

## Screens

Staff page: `/admin/manufacturing`. Django admin: printers, spools, print jobs with *Stop print job*, inspections and cost records.

## Permissions

`accounts.manage_manufacturing`. Customers see the status of their own order.

## Processes

[PROC-016](../../05-processes/PROCESS_CATALOG.md)

## Integrations

None. Printers are operated by hand.

## Testing

Job steps, compatibility, spools, quality, cost and cancelled orders.

## Known limitations

- There is no network connection to printers; the flag `bambu_lab_connector` only exists.

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-136 | [`manufacturing.Printer`](../../06-database/tables/manufacturing.md#db-136--manufacturingprinter) | The shop's printers with size, materials and maintenance dates |
| DB-020 | [`manufacturing.MaintenanceLog`](../../06-database/tables/manufacturing.md#db-020--manufacturingmaintenancelog) | Maintenance done on a printer |
| DB-137 | [`manufacturing.Spool`](../../06-database/tables/manufacturing.md#db-137--manufacturingspool) | Material spools with the remaining weight |
| DB-021 | [`manufacturing.PrintJob`](../../06-database/tables/manufacturing.md#db-021--manufacturingprintjob) | A print to make for a paid quote or an approved personalised order |
| DB-022 | [`manufacturing.PrintJobEvent`](../../06-database/tables/manufacturing.md#db-022--manufacturingprintjobevent) | Every step of a print job |
| DB-139 | [`manufacturing.QCChecklistTemplate`](../../06-database/tables/manufacturing.md#db-139--manufacturingqcchecklisttemplate) | Quality checklists |
| DB-023 | [`manufacturing.QualityInspection`](../../06-database/tables/manufacturing.md#db-023--manufacturingqualityinspection) | The result of a quality check |
| DB-024 | [`manufacturing.PackingChecklist`](../../06-database/tables/manufacturing.md#db-024--manufacturingpackingchecklist) | The packing check of a print job |
| DB-138 | [`manufacturing.JobCostRecord`](../../06-database/tables/manufacturing.md#db-138--manufacturingjobcostrecord) | Actual material, machine and labour cost of a print job |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `get_printer_connector` | `manufacturing/connectors.py` | Return the active PrinterConnector (ManualPrinterConnector by default). |
| `create_printer` | `manufacturing/services.py` | — |
| `update_printer` | `manufacturing/services.py` | — |
| `log_printer_maintenance` | `manufacturing/services.py` | — |
| `create_spool` | `manufacturing/services.py` | — |
| `send_due_maintenance_reminders` | `manufacturing/services.py` | Send email reminders for active printers whose maintenance due date has arrived. |
| `is_printer_compatible` | `manufacturing/services.py` | Check whether printer is active/online, supports material, and fits dimensions. |
| `suggest_compatible_printer` | `manufacturing/services.py` | — |
| `get_production_queue` | `manufacturing/services.py` | — |
| `get_operator_console_jobs` | `manufacturing/services.py` | The production queue plus every job still waiting on an operator: QC for completed jobs, |
| `create_print_job_for_paid_order` | `manufacturing/services.py` | Idempotently create a PrintJob when a custom-print quote order becomes paid. |
| `create_print_job_for_personalised_order` | `manufacturing/services.py` | Create a PrintJob for a 3F PersonalisedOrder only after customer design approval. |
| `assign_print_job` | `manufacturing/services.py` | — |
| `cancel_print_jobs_for_order` | `manufacturing/services.py` | Cancel a cancelled order's jobs that have not started printing. Returns how many. |
| `close_job_of_cancelled_order` | `manufacturing/services.py` | Staff decision: stop or write off a started job whose order was cancelled. |
| `start_print_job` | `manufacturing/services.py` | — |
| `pause_print_job` | `manufacturing/services.py` | — |
| `complete_print_job` | `manufacturing/services.py` | — |
| `fail_print_job` | `manufacturing/services.py` | — |
| `reprint_failed_job` | `manufacturing/services.py` | — |
| `assert_order_ready_to_ship` | `manufacturing/services.py` | Block shipping until every PrintJob of the order has passed QC/packing. |
| `inspect_print_job` | `manufacturing/services.py` | Record QC inspection pass/fail; passing computes cost, failing triggers rework. |
| `pack_print_job` | `manufacturing/services.py` | — |
| `handoff_order_to_shipping` | `manufacturing/services.py` | Verify QC gate and create Phase 2 Shipment for a manufactured order. |
| `compute_order_margin_report` | `manufacturing/services.py` | Compute quoted vs actual manufacturing cost and margin for an order. |
| `get_manufacturing_dashboard_metrics` | `manufacturing/services.py` | Return printer utilisation, queue length, failure rate, material usage, and OTD. |
| `get_customer_order_manufacturing_status` | `manufacturing/services.py` | — |
| `check_printer_maintenance_reminders_task` | `manufacturing/tasks.py` | Scheduled task to send reminders for printers with due maintenance. |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `check-printer-maintenance-reminders` | `manufacturing.tasks.check_printer_maintenance_reminders_task` | daily at 08:00 (Indian time) |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-186](../../07-api/api-modules/manufacturing.md#api-186--get-apiv1manufacturingdashboard) | GET `/api/v1/manufacturing/dashboard/` | Staff: `accounts.manage_manufacturing` |
| [API-187](../../07-api/api-modules/manufacturing.md#api-187--get-apiv1manufacturingjobs) | GET `/api/v1/manufacturing/jobs/` | Staff: `accounts.manage_manufacturing` |
| [API-188](../../07-api/api-modules/manufacturing.md#api-188--post-apiv1manufacturingjobsuuidjob_idassign) | POST `/api/v1/manufacturing/jobs/<uuid:job_id>/assign/` | Staff: `accounts.manage_manufacturing` |
| [API-189](../../07-api/api-modules/manufacturing.md#api-189--post-apiv1manufacturingjobsuuidjob_idcomplete) | POST `/api/v1/manufacturing/jobs/<uuid:job_id>/complete/` | Staff: `accounts.manage_manufacturing` |
| [API-190](../../07-api/api-modules/manufacturing.md#api-190--post-apiv1manufacturingjobsuuidjob_idfail) | POST `/api/v1/manufacturing/jobs/<uuid:job_id>/fail/` | Staff: `accounts.manage_manufacturing` |
| [API-191](../../07-api/api-modules/manufacturing.md#api-191--post-apiv1manufacturingjobsuuidjob_idinspect) | POST `/api/v1/manufacturing/jobs/<uuid:job_id>/inspect/` | Staff: `accounts.manage_manufacturing` |
| [API-192](../../07-api/api-modules/manufacturing.md#api-192--post-apiv1manufacturingjobsuuidjob_idpack) | POST `/api/v1/manufacturing/jobs/<uuid:job_id>/pack/` | Staff: `accounts.manage_manufacturing` |
| [API-193](../../07-api/api-modules/manufacturing.md#api-193--post-apiv1manufacturingjobsuuidjob_idpause) | POST `/api/v1/manufacturing/jobs/<uuid:job_id>/pause/` | Staff: `accounts.manage_manufacturing` |
| [API-194](../../07-api/api-modules/manufacturing.md#api-194--post-apiv1manufacturingjobsuuidjob_idreprint) | POST `/api/v1/manufacturing/jobs/<uuid:job_id>/reprint/` | Staff: `accounts.manage_manufacturing` |
| [API-195](../../07-api/api-modules/manufacturing.md#api-195--post-apiv1manufacturingjobsuuidjob_idstart) | POST `/api/v1/manufacturing/jobs/<uuid:job_id>/start/` | Staff: `accounts.manage_manufacturing` |
| [API-196](../../07-api/api-modules/manufacturing.md#api-196--post-apiv1manufacturingjobsfrom-personaliseduuidorder_id) | POST `/api/v1/manufacturing/jobs/from-personalised/<uuid:order_id>/` | Staff: `accounts.manage_manufacturing` |
| [API-197](../../07-api/api-modules/manufacturing.md#api-197--get-apiv1manufacturingordersintorder_idcustomer-status) | GET `/api/v1/manufacturing/orders/<int:order_id>/customer-status/` | Signed in |
| [API-198](../../07-api/api-modules/manufacturing.md#api-198--get-apiv1manufacturingordersintorder_idmargin) | GET `/api/v1/manufacturing/orders/<int:order_id>/margin/` | Staff: `accounts.manage_manufacturing` |
| [API-199](../../07-api/api-modules/manufacturing.md#api-199--post-apiv1manufacturingordersintorder_idship) | POST `/api/v1/manufacturing/orders/<int:order_id>/ship/` | Staff: `accounts.manage_manufacturing` |
| [API-200](../../07-api/api-modules/manufacturing.md#api-200--get-apiv1manufacturingprinters) | GET `/api/v1/manufacturing/printers/` | Staff: `accounts.manage_manufacturing` |
| [API-201](../../07-api/api-modules/manufacturing.md#api-201--post-apiv1manufacturingprinters) | POST `/api/v1/manufacturing/printers/` | Staff: `accounts.manage_manufacturing` |
| [API-202](../../07-api/api-modules/manufacturing.md#api-202--get-apiv1manufacturingprintersuuidprinter_id) | GET `/api/v1/manufacturing/printers/<uuid:printer_id>/` | Staff: `accounts.manage_manufacturing` |
| [API-203](../../07-api/api-modules/manufacturing.md#api-203--patch-apiv1manufacturingprintersuuidprinter_id) | PATCH `/api/v1/manufacturing/printers/<uuid:printer_id>/` | Staff: `accounts.manage_manufacturing` |
| [API-204](../../07-api/api-modules/manufacturing.md#api-204--post-apiv1manufacturingprintersuuidprinter_idmaintenance) | POST `/api/v1/manufacturing/printers/<uuid:printer_id>/maintenance/` | Staff: `accounts.manage_manufacturing` |
| [API-205](../../07-api/api-modules/manufacturing.md#api-205--get-apiv1manufacturingspools) | GET `/api/v1/manufacturing/spools/` | Staff: `accounts.manage_manufacturing` |
| [API-206](../../07-api/api-modules/manufacturing.md#api-206--post-apiv1manufacturingspools) | POST `/api/v1/manufacturing/spools/` | Staff: `accounts.manage_manufacturing` |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| printers | — |
| spools | — |
| print jobs | Stop print job (its order was cancelled) |
| qc checklist templates | — |
| quality inspections | — |
| packing checklists | — |
| job cost records | — |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [common](common.md), [events](events.md), [inventory](inventory.md), [notifications](notifications.md), [orders](orders.md), [pricing](pricing.md), [printing](printing.md), [quotations](quotations.md), [shipping](shipping.md)
- **Used by:** [common](common.md), [orders](orders.md), [payments](payments.md), [shipping](shipping.md)
- **Tests** in `backend/manufacturing/tests/`: `test_manufacturing_jobs.py`, `test_manufacturing_registry.py`, `test_operator_console_list.py`, `test_operator_workflow.py`, `test_order_cancelled.py`, `test_qc_costing_dashboard.py`, `test_ship_gate.py`

<!-- generated:end -->
