from __future__ import annotations

from celery import shared_task

from labelprint.services import purge_old_print_data


@shared_task
def purge_label_print_data_task() -> dict[str, int]:
    """Daily: drop used agent nonces and the scripts of long-finished print orders."""
    return purge_old_print_data()
