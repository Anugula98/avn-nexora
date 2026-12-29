from __future__ import annotations

import logging
import os
import re
from typing import Any

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration, ignore_logger_for_events

#: Newer Sentry versions collect all of this unless told otherwise.
NO_CUSTOMER_DATA: dict[str, Any] = {
    "user_info": False,
    "cookies": {"mode": "off"},
    "http_headers": {"request": {"mode": "off"}},
    "http_bodies": [],
    "url_query_params": {"mode": "off"},
    "stack_frame_variables": False,
    "database_query_data": False,
    "queues": False,  # job arguments hold email addresses
}


#: Errors in the log that say again what another check already reports, many times over.
NOT_REPORTED = (
    "common.views",  # /readyz: the uptime check
    "celery.beat",  # the monitor "workers"
    "celery.worker.consumer.consumer",  # the same
    "django.security.DisallowedHost",  # robots that try addresses
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def without_emails(value: Any) -> Any:
    """Mail servers and the database repeat the customer's address in their errors."""
    if isinstance(value, str):
        return EMAIL.sub("<email>", value)
    if isinstance(value, dict):
        return {key: without_emails(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [without_emails(item) for item in value]
    return value


def init_sentry(dsn: str, **overrides: Any) -> None:
    """Report errors to Sentry without customer data (addresses, emails, cookies, tokens).

    An error message is sent as it is, apart from email addresses: never put personal data in one.
    """
    for name in NOT_REPORTED:
        ignore_logger_for_events(name)
    options: dict[str, Any] = {
        "dsn": dsn,
        "environment": os.environ.get("SENTRY_ENVIRONMENT") or None,
        "traces_sample_rate": float(os.environ.get("SENTRY_TRACES_SAMPLE_RATE", "0.1")),
        "data_collection": NO_CUSTOMER_DATA,
        "max_request_body_size": "never",
        # Since version 3 an error in the log is no longer reported by itself, while every line
        # from INFO on is copied to Sentry. The shop's alarms need the first and not the second.
        "integrations": [LoggingIntegration(level=None, event_level=logging.ERROR)],
        "before_send": lambda event, hint: without_emails(event),
    }
    sentry_sdk.init(**{**options, **overrides})
