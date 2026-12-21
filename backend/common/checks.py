"""System checks for deployment settings (run by manage.py check, and at server start)."""

from __future__ import annotations

import os
from typing import Any

from django.conf import settings
from django.core.checks import Error, Warning, register

from common.cloudinary_storage import cloudinary_url_is_usable
from integrations.shipping import COURIERS, courier_problem, server_courier


@register("security")
def check_malware_scanning(app_configs: Any, **kwargs: Any) -> list[Error | Warning]:
    """Uploads must be scanned where REQUIRE_MALWARE_SCAN is set (production settings).

    Without ClamAV, printing.scanner treats every upload except the EICAR test file as clean.
    """
    if not getattr(settings, "REQUIRE_MALWARE_SCAN", False) or getattr(
        settings, "CLAMAV_ENABLED", False
    ):
        return []
    if getattr(settings, "ALLOW_UNSCANNED_UPLOADS", False):
        return [
            Warning(
                "Uploaded files are NOT scanned for malware (ALLOW_UNSCANNED_UPLOADS is set).",
                hint="Acceptable for a staging stack only. Set CLAMAV_ENABLED for production.",
                id="avn.W001",
            )
        ]
    return [
        Error(
            "CLAMAV_ENABLED is off: uploaded files would not be scanned for malware.",
            hint="Run clamd and set CLAMAV_ENABLED=True, CLAMAV_HOST and CLAMAV_PORT. "
            "To run without scanning on purpose (staging only), set ALLOW_UNSCANNED_UPLOADS=True.",
            id="avn.E001",
        )
    ]


@register("security")
def check_cloudinary(app_configs: Any, **kwargs: Any) -> list[Error | Warning]:
    """Half-set or unreadable credentials stop uploads; none means files on this disk."""
    url = getattr(settings, "CLOUDINARY_URL", "")
    if url:
        if cloudinary_url_is_usable(url):
            return []
        return [  # never show the value: it holds the secret
            Error(
                "CLOUDINARY_URL cannot be read: no customer file could be saved.",
                hint="It must look like cloudinary://KEY:SECRET@CLOUD_NAME, without quotes, < >, "
                "spaces or its own name in front. Or remove it and set CLOUDINARY_CLOUD_NAME, "
                "CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET.",
                id="avn.E002",
            )
        ]
    names = ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")
    missing = [name for name in names if not getattr(settings, name, "")]
    if missing and len(missing) < len(names):
        return [
            Error(
                f"Cloudinary is only partly configured. Missing: {', '.join(missing)}.",
                hint="Set CLOUDINARY_URL, or all three CLOUDINARY_* values, or none of them.",
                id="avn.E002",
            )
        ]
    if missing and getattr(settings, "WARN_LOCAL_FILE_STORAGE", False):
        return [
            Warning(
                "Cloudinary is not configured: uploaded files stay on this server's disk.",
                hint="Hosts such as Render empty the disk at every deploy. Set CLOUDINARY_URL, or "
                "mount a persistent, backed-up volume and silence this with "
                "ALLOW_LOCAL_FILE_STORAGE=True.",
                id="avn.W002",
            )
        ]
    return []


@register("security")
def check_email(app_configs: Any, **kwargs: Any) -> list[Error | Warning]:
    """A new customer can sign in only after opening the link in the first email."""
    if not settings.REQUIRE_EMAIL:
        return []
    if not settings.EMAIL_BACKEND.endswith("smtp.EmailBackend"):
        return [
            Warning(
                f"Emails are NOT sent to customers (EMAIL_BACKEND is {settings.EMAIL_BACKEND}).",
                hint="Acceptable for a staging stack only. Remove EMAIL_BACKEND for production.",
                id="avn.W004",
            )
        ]
    problems = []
    if not settings.EMAIL_HOST:
        problems.append("EMAIL_HOST is not set: no email can be sent.")
    if not settings.FRONTEND_URL.startswith("https://"):
        problems.append(
            "NEXT_PUBLIC_SITE_URL is not the shop's https:// address: links in emails would open "
            f"{settings.FRONTEND_URL or 'nothing'}."
        )
    if not problems:
        return []
    return [
        Error(
            " ".join(problems),
            hint="Set them on the API and the worker (docs/PRODUCTION_RENDER.md). A staging stack "
            "without a mail provider sets "
            "EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend instead.",
            id="avn.E004",
        )
    ]


@register("security")
def check_client_ip(app_configs: Any, **kwargs: Any) -> list[Error | Warning]:
    """Behind a proxy, visitors are told apart only with these settings (launch gate L-61)."""
    if not settings.REQUIRE_CLIENT_IP:
        return []
    if not settings.CLIENT_IP_HEADER:
        problem = "CLIENT_IP_HEADER is not set"
    elif settings.CLIENT_IP_HEADER.lower() == "cf-connecting-ip" and not settings.SHOP_PROXY_SECRET:
        problem = "SHOP_PROXY_SECRET is not set"
    else:
        return []
    return [
        Warning(
            f"{problem}: customers share one limit on sign-up and password reset, and the audit "
            "log shows a server's address instead of theirs.",
            hint="Set them as in render.production.yaml (docs/PRODUCTION_RENDER.md).",
            id="avn.W006",
        )
    ]


@register("security")
def check_payment_keys(app_configs: Any, **kwargs: Any) -> list[Error | Warning]:
    """With test keys a published test card "pays": the order becomes Paid without any money."""
    if not getattr(settings, "REQUIRE_RAZORPAY", False) or not os.environ.get(
        "RAZORPAY_KEY_ID", ""
    ).strip().startswith("rzp_test_"):
        return []
    return [
        Warning(
            "Razorpay test keys are set: orders are marked paid without any money.",
            hint="Acceptable for a staging stack only. Production needs the rzp_live_ keys.",
            id="avn.W005",
        )
    ]


@register("security")
def check_webhook_secret(app_configs: Any, **kwargs: Any) -> list[Error | Warning]:
    """Without it every payment message from Razorpay is refused."""
    key_id = os.environ.get("RAZORPAY_KEY_ID", "").strip()
    if (
        not getattr(settings, "REQUIRE_RAZORPAY", False)
        or not key_id
        or os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip()
    ):
        return []
    live = not key_id.startswith("rzp_test_")
    return [
        (Error if live else Warning)(
            "RAZORPAY_WEBHOOK_SECRET is not set: payment messages from Razorpay are refused.",
            hint="Enter the secret of the webhook in the Razorpay dashboard. It is not the key "
            "secret.",
            id="avn.E005" if live else "avn.W008",
        )
    ]


@register("security")
def check_courier(app_configs: Any, **kwargs: Any) -> list[Error | Warning]:
    """Production ships with a real courier, or not at all (launch gate L-56).

    Looks at the server's settings only: the flags that choose between the couriers are in the
    database, which may not be reachable here. Django admin warns when a flag has no login.
    """
    if not settings.REQUIRE_COURIER:
        return []
    names = [server_courier()] if server_courier() else list(COURIERS)
    problems = [courier_problem(name) for name in names]
    if not all(problems):
        return []
    if settings.ALLOW_FAKE_COURIER:
        return [
            Warning(
                "Shipments use the fake courier (ALLOW_FAKE_COURIER is set): nothing is delivered.",
                hint="Acceptable for a staging stack only.",
                id="avn.W003",
            )
        ]
    return [
        Error(
            " ".join(problems),
            hint="One courier is enough. See docs/INTEGRATIONS.md. To run with the fake courier on "
            "purpose (staging only), set ALLOW_FAKE_COURIER=True.",
            id="avn.E003",
        )
    ]
