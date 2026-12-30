# Support and service

`support` · Implemented; inbound email is not connected

## Business purpose

Tickets, service requests and help articles.

## Design

Tickets and service requests with their own status rules. Attachments are checked and stored privately. Inbound email finds its ticket by the number in the subject or text.

## Features

- Tickets with priority and deadlines
- Automatic assignment
- Internal notes
- Attachments
- Reply templates
- Service requests with a quote
- Help articles and suggestions

## Rules

- Response and solution deadlines are 1 and 8 hours for urgent, 4 and 24 for high, 12 and 48 for medium, 24 and 72 for low ([BR-R30](../../01-business/BUSINESS_RULES.md)).
- A job checks the deadlines every 15 minutes, marks late tickets and emails the support agents once per missed deadline; without an agent, the admins.
- Attachments have at most 10 MB.
- An inbound email from another address than the ticket's customer becomes an internal note for staff, never the customer's message.

## Screens

Shop: `/support`. Django admin: tickets, messages, templates, rules, service requests and help articles. A ticket's status changes only through the actions (reply, in progress, resolved, closed); category, priority and assignee can be edited.

## Permissions

Owner for tickets. `accounts.manage_support` for staff. Inbound email needs the shared secret.

## Processes

[PROC-019](../../05-processes/PROCESS_CATALOG.md), [PROC-020](../../05-processes/PROCESS_CATALOG.md)

## Integrations

A mail provider that forwards inbound email (not set up).

## Testing

Tickets, deadlines, inbound email, service steps, articles and reports.

## Known limitations

- Support by email is not connected ([PROD-017](../../PRODUCTION_LAUNCH_BLOCKERS.md#prod-017)).

## Reference

This part is generated from the code by `backend/scripts/generate_reference_docs.py`.

<!-- generated:start -->

### Tables

| ID | Model | Purpose |
| --- | --- | --- |
| DB-032 | [`support.SupportTicket`](../../06-database/tables/support.md#db-032--supportsupportticket) | A customer question with priority and deadlines |
| DB-033 | [`support.TicketMessage`](../../06-database/tables/support.md#db-033--supportticketmessage) | Messages and internal notes of a ticket |
| DB-034 | [`support.TicketAttachment`](../../06-database/tables/support.md#db-034--supportticketattachment) | Files on a ticket, in private storage |
| DB-144 | [`support.CannedReply`](../../06-database/tables/support.md#db-144--supportcannedreply) | Reply templates |
| DB-035 | [`support.TicketAssignmentRule`](../../06-database/tables/support.md#db-035--supportticketassignmentrule) | Who gets tickets of a category |
| DB-036 | [`support.ServiceRequest`](../../06-database/tables/support.md#db-036--supportservicerequest) | A printer repair, installation or maintenance request |
| DB-037 | [`support.ServiceRequestStatusHistory`](../../06-database/tables/support.md#db-037--supportservicerequeststatushistory) | Every step of a service request |
| DB-169 | [`support.HelpTopic`](../../06-database/tables/support.md#db-169--supporthelptopic) | Topics of the Support page |
| DB-145 | [`support.HelpArticle`](../../06-database/tables/support.md#db-145--supporthelparticle) | Help articles and frequently asked questions |

### Functions

| Function | File | What it does |
| --- | --- | --- |
| `read_attachment` | `support/services.py` | — |
| `purge_old_ticket_files` | `support/services.py` | Delete the files of tickets that ended before ``older_than``; the ticket stays. |
| `purge_old_tickets` | `support/services.py` | Delete tickets with their messages that ended before ``older_than``. |
| `validate_ticket_attachment` | `support/services.py` | — |
| `tickets_for_warranty_claims` | `support/services.py` | The tickets opened about each warranty claim, newest first. |
| `create_ticket` | `support/services.py` | — |
| `list_customer_tickets` | `support/services.py` | — |
| `assert_ticket_access` | `support/services.py` | Return True if user is Support Agent/staff; raise PermissionError for non-owners. |
| `add_ticket_attachment` | `support/services.py` | — |
| `reply_to_ticket` | `support/services.py` | — |
| `ingest_inbound_email` | `support/services.py` | Thread an inbound customer email reply onto the matching SupportTicket. |
| `set_ticket_status` | `support/services.py` | Staff change a ticket's status without writing to the customer. |
| `flag_sla_breaches` | `support/services.py` | Flag tickets whose first-response or resolution deadline has passed, and tell support. |
| `create_service_request` | `support/services.py` | — |
| `assert_service_request_access` | `support/services.py` | — |
| `transition_service_request` | `support/services.py` | — |
| `search_help_articles` | `support/services.py` | — |
| `get_support_cockpit_report` | `support/services.py` | — |
| `check_support_sla_breaches` | `support/tasks.py` | — |
| `purge_old_ticket_files_task` | `support/tasks.py` | — |
| `purge_old_tickets_task` | `support/tasks.py` | — |

### Scheduled jobs

| Job | Task | Normal time (staff can change it) |
| --- | --- | --- |
| `purge-old-ticket-files` | `support.tasks.purge_old_ticket_files_task` | daily at 04:30 (Indian time) |
| `purge-old-tickets` | `support.tasks.purge_old_tickets_task` | daily at 04:40 (Indian time) |
| `check-support-deadlines` | `support.tasks.check_support_sla_breaches` | every 900 s |

### API operations

| ID | Operation | Access |
| --- | --- | --- |
| [API-302](../../07-api/api-modules/support.md#api-302--get-apiv1supportadminassignment-rules) | GET `/api/v1/support/admin/assignment-rules/` | Staff: `accounts.manage_support` |
| [API-303](../../07-api/api-modules/support.md#api-303--post-apiv1supportadminassignment-rules) | POST `/api/v1/support/admin/assignment-rules/` | Staff: `accounts.manage_support` |
| [API-304](../../07-api/api-modules/support.md#api-304--get-apiv1supportadmincanned-replies) | GET `/api/v1/support/admin/canned-replies/` | Staff: `accounts.manage_support` |
| [API-305](../../07-api/api-modules/support.md#api-305--post-apiv1supportadmincanned-replies) | POST `/api/v1/support/admin/canned-replies/` | Staff: `accounts.manage_support` |
| [API-306](../../07-api/api-modules/support.md#api-306--post-apiv1supportadminkb) | POST `/api/v1/support/admin/kb/` | Staff: `accounts.manage_support` |
| [API-307](../../07-api/api-modules/support.md#api-307--get-apiv1supportadminreports) | GET `/api/v1/support/admin/reports/` | Staff: `accounts.manage_support` |
| [API-308](../../07-api/api-modules/support.md#api-308--post-apiv1supportadminsla-check) | POST `/api/v1/support/admin/sla-check/` | Staff: `accounts.manage_support` |
| [API-309](../../07-api/api-modules/support.md#api-309--get-apiv1supportadmintickets) | GET `/api/v1/support/admin/tickets/` | Staff: `accounts.manage_support` |
| [API-310](../../07-api/api-modules/support.md#api-310--post-apiv1supportadminticketsuuidticket_idassign) | POST `/api/v1/support/admin/tickets/<uuid:ticket_id>/assign/` | Staff: `accounts.manage_support` |
| [API-311](../../07-api/api-modules/support.md#api-311--get-apiv1supportattachmentsintattachment_iddownload-link) | GET `/api/v1/support/attachments/<int:attachment_id>/download-link/` | Signed in |
| [API-312](../../07-api/api-modules/support.md#api-312--get-apiv1supportattachmentsintattachment_iddownload) | GET `/api/v1/support/attachments/<int:attachment_id>/download/` | Signed in |
| [API-313](../../07-api/api-modules/support.md#api-313--post-apiv1supportinbound-email) | POST `/api/v1/support/inbound-email/` | Public |
| [API-314](../../07-api/api-modules/support.md#api-314--get-apiv1supportkb) | GET `/api/v1/support/kb/` | Public |
| [API-315](../../07-api/api-modules/support.md#api-315--get-apiv1supportkbsuggest) | GET `/api/v1/support/kb/suggest/` | Public |
| [API-316](../../07-api/api-modules/support.md#api-316--get-apiv1supportservice-requests) | GET `/api/v1/support/service-requests/` | Signed in |
| [API-317](../../07-api/api-modules/support.md#api-317--post-apiv1supportservice-requests) | POST `/api/v1/support/service-requests/` | Signed in |
| [API-318](../../07-api/api-modules/support.md#api-318--get-apiv1supportservice-requestsuuidrequest_id) | GET `/api/v1/support/service-requests/<uuid:request_id>/` | Signed in |
| [API-319](../../07-api/api-modules/support.md#api-319--post-apiv1supportservice-requestsuuidrequest_idtransition) | POST `/api/v1/support/service-requests/<uuid:request_id>/transition/` | Signed in |
| [API-320](../../07-api/api-modules/support.md#api-320--get-apiv1supporttickets) | GET `/api/v1/support/tickets/` | Signed in |
| [API-321](../../07-api/api-modules/support.md#api-321--post-apiv1supporttickets) | POST `/api/v1/support/tickets/` | Signed in |
| [API-322](../../07-api/api-modules/support.md#api-322--get-apiv1supportticketsuuidticket_id) | GET `/api/v1/support/tickets/<uuid:ticket_id>/` | Signed in |
| [API-323](../../07-api/api-modules/support.md#api-323--post-apiv1supportticketsuuidticket_idattachments) | POST `/api/v1/support/tickets/<uuid:ticket_id>/attachments/` | Signed in |
| [API-324](../../07-api/api-modules/support.md#api-324--post-apiv1supportticketsuuidticket_idreply) | POST `/api/v1/support/tickets/<uuid:ticket_id>/reply/` | Signed in |

### Django admin screens

| Screen | Own actions |
| --- | --- |
| support tickets | Reply to selected ticket; Mark selected tickets in progress; Mark selected tickets resolved; Close selected tickets |
| ticket messages | — |
| ticket attachments | — |
| canned replys | — |
| ticket assignment rules | — |
| service requests | — |
| service request status historys | — |
| help articles | — |

### Dependencies and tests

- **Uses:** [accounts](accounts.md), [audit](audit.md), [common](common.md), [notifications](notifications.md), [printing](printing.md)
- **Used by:** [accounts](accounts.md), [cms](cms.md), [common](common.md), [returns](returns.md)
- **Tests** in `backend/support/tests/`: `test_admin_workflows.py`, `test_deadlines.py`, `test_file_retention.py`, `test_help_topics.py`, `test_inbound_secret_setting.py`, `test_inbound_sender.py`, `test_service_requests_kb_reports.py`, `test_support_desk.py`

<!-- generated:end -->
