"""F1: PostgreSQL trigger capping the sum of refunds per payment at the amount paid.

Pre-check: any existing payment whose children already exceed the cap aborts the migration
with the offending ids, so the trigger is never created over bad data.
"""

from django.db import migrations

from common.migration_utils import MigrationPrecheckError
from common.pg_triggers import existing_sum_violations, sum_cap_trigger

ARGS = dict(
    child_table="payments_refund",
    child_fk="payment_id",
    child_amount="amount_inr",
    parent_table="payments_payment",
    parent_amount="amount_inr",
)


def precheck(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    bad = existing_sum_violations(schema_editor.connection, **ARGS)
    if bad:
        raise MigrationPrecheckError(
            f"refund total exceeds amount paid already exceeded (id, cap, sum): {bad}"
        )


class Migration(migrations.Migration):
    dependencies = [("payments", "0004_f1_db_constraints")]

    operations = [
        migrations.RunPython(precheck, migrations.RunPython.noop),
        sum_cap_trigger(
            name="refund_total_lte_paid", message="refund total exceeds amount paid", **ARGS
        ),
    ]
