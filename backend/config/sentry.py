from __future__ import annotations

import os
from typing import Any

import sentry_sdk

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


def init_sentry(dsn: str, **overrides: Any) -> None:
    """Report errors to Sentry without customer data (addresses, emails, cookies, tokens).

    An error message is sent as it is, so never put personal data in one.
    """
    options: dict[str, Any] = {
        "dsn": dsn,
        "environment": os.environ.get("SENTRY_ENVIRONMENT") or None,
        "traces_sample_rate": float(os.environ.get("SENTRY_TRACES_SAMPLE_RATE", "0.1")),
        "data_collection": NO_CUSTOMER_DATA,
        "max_request_body_size": "never",
    }
    sentry_sdk.init(**{**options, **overrides})
