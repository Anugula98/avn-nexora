# Design note: approval before a reprint

Status: **design only. Nothing here is built.** It needs a business decision (who approves, and above which
size) before any code.

## What happens today

- A job printed before can be printed again only with a reason of 5 to 255 characters
  (`labels.services.print_job_by_id` → `reprint_job`; the API and the thermal queue both go through it).
- Every print is written to the append-only `LabelPrintEvent` (`action = reprinted`, `reason`, `performed_by`,
  `copies_total`). The database refuses a reprint event with an empty reason (`lblevent_reprint_needs_reason`).
- Anyone with `print_labels` can reprint. Nobody approves it first.

The risk this note answers: a reprint creates labels (MRP, warranty, serial barcodes) that look exactly like
the first print. Duplicate serial or warranty labels can be used for a false warranty claim or to relabel stock.

## Proposal

Reuse the pattern the shop already has for stock adjustments (`InventoryAdjustment`: pending → approved or
rejected, `requested_by`, `approved_by`, `approved_at`, approver must differ from requester).

1. **New table `labels_reprintrequest`** (new table only; no change to an existing table):
   `job` (FK, PROTECT), `copies_total`, `output` (`pdf`/`zpl`), `printer` (nullable, for thermal), `reason`,
   `status` (`pending`, `approved`, `rejected`, `used`, `expired`), `requested_by`, `decided_by`, `decided_at`,
   `decision_note`, `expires_at`, `created_at`.
   Constraints: `decided_by <> requested_by`; `reason <> ''`; one `pending` request per job (partial unique index).
2. **When approval is needed**, decided by settings so the owner can tune it without code:
   - `LABEL_REPRINT_APPROVAL` = `off` (today's behaviour) / `serial_only` / `always`;
   - `serial_only`: only jobs whose template contains a serial or warranty barcode, or more than
     `LABEL_REPRINT_FREE_COPIES` labels (for example 20).
3. **Flow**: reprint asked → request `pending` and audit event → a user with the new permission
   `approve_label_reprints` (not the requester) approves or rejects with a note → the requester prints **once**
   from the approved request (status `used`, linked to the `LabelPrintEvent`). Unused approvals expire after
   24 hours. The thermal queue accepts a reprint only with an approved, unused request.
4. **Who approves**: proposed Admin and Super Admin; optionally Inventory Manager. This is the decision needed.
5. **Screens**: "Waiting for approval" on the print screen; an approver list in the shop (`/admin/labels`)
   and read-only in Django admin.
6. **Behind the existing flag** `label_management`, and off by default (`LABEL_REPRINT_APPROVAL=off`).

## Tests it would need

Requester cannot approve their own request; an approval prints exactly once; an expired or rejected request
cannot print; the thermal queue refuses a reprint without an approved request; audit events for request,
decision and use; permission matrix rows for the new routes.

## Questions for the owner

1. Which reprints need approval: none, serial/warranty labels only, above N labels, or all?
2. Who may approve?
3. Is 24 hours the right life for an approval?
