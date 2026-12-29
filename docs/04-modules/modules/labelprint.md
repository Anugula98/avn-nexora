# Label print queue

`labelprint` · Implemented and tested on Linux behind a flag; the Windows agent has not run on Windows

## Business purpose

Signed print orders for thermal printers, taken by a print agent on a shop PC.

## Design

The agent asks the server for work over HTTPS; nothing connects to the shop PC. Each request is signed with the agent's Ed25519 key; each order is signed by the server, expires, and is delivered once. Protocol: [print_agent_protocol.md](../../abms/print_agent_protocol.md). Threats and controls: [print_agent_threat_model.md](../../abms/print_agent_threat_model.md).

## Features

- Agents with one-time enrolment codes and revocation
- Printers with Windows queue name, dpi and media width
- Print orders with states, stuck-order detection and cancellation
- ZPL command allow-list checked on the server and on the agent

## Rules

- A queued order cannot change what it prints.
- An order is never delivered twice; a crashed print is queued again by staff with a reason.
- Without the secret `LABEL_JOB_SIGNING_KEY` no order can be queued.

## Screens

Shop: `/admin/labels/printers` and the print queue on `/admin/labels`. Django admin: *Print agents*, *Label printers*, *Print tasks*.

## Permissions

`accounts.print_labels` to read and queue; `accounts.manage_labels` to manage agents and printers. The agent routes are signed by the agent; enrolment is public with a one-time code. Every route answers 404 while the `label_management` flag is off.

## Processes

None yet.

## Integrations

The Windows print agent in `print-agent/` (Go).

## Testing

`pytest labelprint`, `go test ./...` in `print-agent`, and `print-agent/e2e/run_e2e.py` (real server and real agent).

## Known limitations

- The agent's Windows spooler and key protection code has never run on Windows.
- The agent is not a Windows service and is not code-signed.

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-161 | [`labelprint.PrintAgent`](../../06-database/tables/labelprint.md#db-161--labelprintprintagent) | A print agent program on a shop PC, with its public key |
| DB-162 | [`labelprint.AgentNonce`](../../06-database/tables/labelprint.md#db-162--labelprintagentnonce) | Request nonces a print agent used, to refuse replays |
| DB-163 | [`labelprint.LabelPrinter`](../../06-database/tables/labelprint.md#db-163--labelprintlabelprinter) | A thermal printer an agent prints to: Windows queue, dpi and media width |
| DB-164 | [`labelprint.PrintTask`](../../06-database/tables/labelprint.md#db-164--labelprintprinttask) | One signed print order for one printer, with its state |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `signing_problem` | `labelprint/checks.py` | Why print orders cannot be signed, or "" when the key is usable. |
| `check_label_signing_key` | `labelprint/checks.py` | — |
| `signing_key` | `labelprint/security.py` | — |
| `server_public_key` | `labelprint/security.py` | — |
| `new_signing_seed` | `labelprint/security.py` | A fresh key for LABEL_JOB_SIGNING_KEY: ``python manage.py make_label_signing_key``. |
| `sha256_hex` | `labelprint/security.py` | — |
| `task_message` | `labelprint/security.py` | The exact bytes the server signs and the agent verifies. Do not change without a new tag. |
| `sign_task_message` | `labelprint/security.py` | — |
| `request_message` | `labelprint/security.py` | — |
| `public_key_is_valid` | `labelprint/security.py` | — |
| `verify_agent_request` | `labelprint/security.py` | Return the agent that signed this request, or raise ``AgentAuthError``. |
| `task_signature_for` | `labelprint/security.py` | — |
| `task_ttl` | `labelprint/services.py` | — |
| `create_agent` | `labelprint/services.py` | A new agent waiting for enrolment. The code is shown once and only its hash is kept. |
| `enrol_agent` | `labelprint/services.py` | Turn a valid one-time code into an active agent with the PC's own public key. |
| `revoke_agent` | `labelprint/services.py` | Stop delivering work at once. Queued orders for its printers are cancelled. |
| `create_printer` | `labelprint/services.py` | — |
| `update_printer` | `labelprint/services.py` | — |
| `purge_old_print_data` | `labelprint/services.py` | Delete agent nonces older than ``security.NONCE_KEEP`` and clear the ZPL of print orders |
| `queue_task` | `labelprint/services.py` | Render the job as ZPL for this printer, sign it and put it in the queue. |
| `cancel_task` | `labelprint/services.py` | — |
| `health_metrics` | `labelprint/services.py` | Figures for /metrics (common/metrics.py) and the alerts that watch them. |
| `stuck_tasks` | `labelprint/services.py` | Orders handed to an agent that never reported back (see the threat model, control 9). |
| `poll_tasks` | `labelprint/services.py` | Hand the agent its waiting orders, once each. |
| `report_result` | `labelprint/services.py` | The agent says whether an order printed. Repeating the same report is harmless. |
| `purge_label_print_data_task` | `labelprint/tasks.py` | Daily: drop used agent nonces and the scripts of long-finished print orders. |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `purge-label-print-data` | `labelprint.tasks.purge_label_print_data_task` | daily at 04:40 (Indian time) |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-364](../../07-api/api-modules/labelprint.md#api-364--post-apiv1labelprintagentenrol) | POST `/api/v1/labelprint/agent/enrol/` | Public · behind flag `label_management` |
| [API-365](../../07-api/api-modules/labelprint.md#api-365--get-apiv1labelprintagenttasks) | GET `/api/v1/labelprint/agent/tasks/` | FlagRequired_label_management, IsSignedAgent · behind flag `label_management` |
| [API-366](../../07-api/api-modules/labelprint.md#api-366--post-apiv1labelprintagenttasksintpkresult) | POST `/api/v1/labelprint/agent/tasks/<int:pk>/result/` | FlagRequired_label_management, IsSignedAgent · behind flag `label_management` |
| [API-367](../../07-api/api-modules/labelprint.md#api-367--get-apiv1labelprintagentwhoami) | GET `/api/v1/labelprint/agent/whoami/` | FlagRequired_label_management, IsSignedAgent · behind flag `label_management` |
| [API-368](../../07-api/api-modules/labelprint.md#api-368--get-apiv1labelprintagents) | GET `/api/v1/labelprint/agents/` | Staff: `manage_labels` · behind flag `label_management` |
| [API-369](../../07-api/api-modules/labelprint.md#api-369--post-apiv1labelprintagents) | POST `/api/v1/labelprint/agents/` | Staff: `manage_labels` · behind flag `label_management` |
| [API-370](../../07-api/api-modules/labelprint.md#api-370--post-apiv1labelprintagentsintpkrevoke) | POST `/api/v1/labelprint/agents/<int:pk>/revoke/` | Staff: `manage_labels` · behind flag `label_management` |
| [API-371](../../07-api/api-modules/labelprint.md#api-371--get-apiv1labelprintprinters) | GET `/api/v1/labelprint/printers/` | Staff: `print_labels to read, manage_labels to change` · behind flag `label_management` |
| [API-372](../../07-api/api-modules/labelprint.md#api-372--post-apiv1labelprintprinters) | POST `/api/v1/labelprint/printers/` | Staff: `print_labels to read, manage_labels to change` · behind flag `label_management` |
| [API-373](../../07-api/api-modules/labelprint.md#api-373--patch-apiv1labelprintprintersintpk) | PATCH `/api/v1/labelprint/printers/<int:pk>/` | Staff: `manage_labels` · behind flag `label_management` |
| [API-374](../../07-api/api-modules/labelprint.md#api-374--get-apiv1labelprintsigning-key) | GET `/api/v1/labelprint/signing-key/` | Staff: `manage_labels` · behind flag `label_management` |
| [API-375](../../07-api/api-modules/labelprint.md#api-375--get-apiv1labelprinttasks) | GET `/api/v1/labelprint/tasks/` | Staff: `print_labels` · behind flag `label_management` |
| [API-376](../../07-api/api-modules/labelprint.md#api-376--post-apiv1labelprinttasks) | POST `/api/v1/labelprint/tasks/` | Staff: `print_labels` · behind flag `label_management` |
| [API-377](../../07-api/api-modules/labelprint.md#api-377--post-apiv1labelprinttasksintpkcancel) | POST `/api/v1/labelprint/tasks/<int:pk>/cancel/` | Staff: `print_labels` · behind flag `label_management` |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| print agents | — |
| label printers | — |
| print tasks | — |

### Commands

`python manage.py make_label_signing_key`, `python manage.py purge_label_print_data`.

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [common](common.md), [labels](labels.md)
- **Used by:** [common](common.md)
- **Tests** in `backend/labelprint/tests/`: `test_agent_vectors.py`, `test_checks.py`, `test_queue.py`

<!-- generated:end -->
