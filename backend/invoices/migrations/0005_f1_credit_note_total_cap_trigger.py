"""F1: PostgreSQL trigger capping the sum of credit notes per invoice at the invoice total.

Pre-check: any existing invoice whose children already exceed the cap aborts the migration
with the offending ids, so the trigger is never created over bad data.
"""

from django.db import migrations

from common.migration_utils import MigrationPrecheckError
from common.pg_triggers import existing_sum_violations, sum_cap_trigger

ARGS = dict(
    child_table="invoices_creditnote",
    child_fk="invoice_id",
    child_amount="amount_inr",
    parent_table="invoices_invoice",
    parent_amount="total_inr",
)


def precheck(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    bad = existing_sum_violations(schema_editor.connection, **ARGS)
    if bad:
        raise MigrationPrecheckError(
            f"credit note total exceeds invoice total already exceeded (id, cap, sum): {bad}"
        )


class Migration(migrations.Migration):
    dependencies = [("invoices", "0004_f1_db_constraints")]

    operations = [
        migrations.RunPython(precheck, migrations.RunPython.noop),
        sum_cap_trigger(
            name="creditnote_total_lte_invoice",
            message="credit note total exceeds invoice total",
            **ARGS,
        ),
    ]
