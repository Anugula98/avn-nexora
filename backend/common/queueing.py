"""Hand work to the background worker without letting a queue outage undo the change itself."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from django.db import transaction
from kombu.exceptions import OperationalError

logger = logging.getLogger(__name__)

#: Raised by ``task.delay`` when Redis cannot be reached.
QUEUE_ERRORS = (OperationalError, ConnectionError, TimeoutError)


def enqueue(task: Any, *args: Any, on_failure: Callable[[], None] | None = None) -> None:
    """Queue ``task`` once the transaction has committed, so the worker sees the saved rows.

    Without a queue the change stays and the loss is logged. Give ``on_failure``, or a periodic
    job that finds unfinished work, for anything that must still happen.
    """

    def send() -> None:
        try:
            task.delay(*args)
        except QUEUE_ERRORS:
            logger.exception("Could not queue %s%r", task.name, args)
            if on_failure is not None:
                on_failure()

    transaction.on_commit(send)
