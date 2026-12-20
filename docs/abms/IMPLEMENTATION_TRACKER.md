# ABMS tracker (re-based on the real repository)

Label printing as a whole: **implemented and tested on Linux; not yet proven on Windows or real printers.**
Applied to the repository on branch `feature/abms-labels` (2026-12-20), not committed. Test counts on that
day: 82 backend tests (`labels`, `labelprint`), 38 shop tests in 4 label files, plus the staff-access tests.

| Phase | Scope | Status |
| --- | --- | --- |
| L1 | Labels and barcodes backend (`labels`) | **Done, tested, flag off** |
| L2 | Next.js staff screens: Label Studio (canvas designer), template list, print jobs and reprints, barcode lookup/assign (`/admin/labels`) | **Done, tested** (46 frontend tests incl. staff-access rules) |
| L3a | ZPL output (203/300/600 dpi) in the labels backend and print screen | **Done, tested; not yet proven on real printers** |
| L3b | Print queue server side: agents, enrolment, signed orders, replay protection, command allow-list (`labelprint`) | **Done, tested** (14 tests) |
| L3c | Staff Printers and agents screen, thermal print queue on `/admin/labels` | **Done, tested** (12 tests) |
| L3e | `selftest` command, read-only `whoami` endpoint, CI job for the agent, guard test for the shared vectors, Windows pilot checklist (`windows_pilot_checklist.md`) | **Done, tested.** The pilot itself needs a person with a Windows PC and a printer |
| L3d | Windows print agent program (`print-agent/`, Go, standard library only) | **Written with the recommended defaults; tested on Linux** (12 Go tests + a real end-to-end run). Windows spooler and DPAPI code compiles but has **not run**; not a service; not signed. See `print-agent/README.md` |
| L4 | Follow-ups after applying: variant search picker instead of raw ids (`GET /labels/variants/`); field list from the server (`GET /labels/variables/`); editing printers; retention of print scripts and nonces (`purge_label_print_data`, daily beat task, `LABEL_SCRIPT_RETENTION_DAYS`); start-up warning `avn.W007` for a missing signing key; template and label count and printer errors in the print queue; self-test steps after creating an agent; "Label printing" section in the Django admin sidebar | **Done, tested on Linux** |
| L4-design | Approval before a reprint ([reprint_approval_design.md](reprint_approval_design.md)); logos and marks on labels ([label_images_design.md](label_images_design.md)) | **Design only**, waiting for owner decisions |
| L4-pilot | Rotation on thermal output (checklist section E); every line of the [Windows pilot checklist](windows_pilot_checklist.md) | **Not done**: needs a person, a Windows PC and the shop's printer |
| L4-ops | Metrics on `/metrics` (`avn_label_agents_silent`, `avn_label_print_tasks_waiting`, `avn_label_print_tasks_stuck`, `avn_label_print_tasks_failed_total`, `avn_label_signing_problem`) and four alerts in `infrastructure/observability/prometheus-alerts.yml`, with promtool tests | **Done, tested on Linux** (backend tests); the promtool tests run in CI only (not run on this computer: no Docker). Nobody is notified until Alertmanager has a receiver |
| P0 | Prerequisites for POS: optional `Order.customer_email`, `unit_cost` on ledger, `pos.Terminal` | **Not started; blocked** on the decisions in `pos_decision_brief.md`. The POS parts of the archive were left out |
| P1 | POS backend: sessions, cash movements, tenders, checkout as Order on POS channel, returns via credit note | After P0 |
| P2 | POS terminal (Next.js), barcode scan, split tender, shift report | After P1 |
| O1 | Offline: PWA + IndexedDB, device registry, number blocks, idempotent push, stock conflict records | After P1; design review |
| R1 | Reports (daily sales by cashier/payment mode, label history), journal posting hooks | After P1 |
| X | Batch/serial enforcement at POS, warranty labels at sale, shipping labels, OMS sync | Existing models cover most; wire after P1 |

POS decision brief and the questions for the CA: `pos_decision_brief.md`.

Open owner decisions: (a) second legal entity soon, or one `Seller` for now; (b) is a walk-in invoice with no
customer email acceptable to the CA; (c) which thermal printers will be certified; (d) Legal Metrology
declarations per product type, from the adviser.
