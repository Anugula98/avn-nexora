"""Stopping the emails that a customer does not need for an order: reviews and cart reminders."""

from __future__ import annotations

from django.conf import settings
from django.core import signing
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from checkout.sellers import public_company
from notifications.models import EmailOptOut, EmailTemplate

#: Emails with an unsubscribe link. All others are about an order, a quote or the account.
OPTIONAL = {EmailTemplate.EVENT_REVIEW_REQUEST, EmailTemplate.EVENT_CART_REMINDER}
SALT = "notifications.unsubscribe"


def has_opted_out(email: str) -> bool:
    return EmailOptOut.objects.filter(email=email.strip().lower()).exists()


def unsubscribe_url(email: str) -> str:
    """The link stays valid: people unsubscribe from old emails too."""
    token = signing.dumps(email.strip().lower(), salt=SALT)
    origin = settings.PUBLIC_API_ORIGIN or settings.FRONTEND_URL
    return f"{origin}{reverse('email-unsubscribe', args=[token])}"


# The signed token is the permission, and mail programs post without a cookie (RFC 8058).
@csrf_exempt
@never_cache
@require_http_methods(["GET", "POST"])
def unsubscribe_view(request: HttpRequest, token: str) -> HttpResponse:
    """GET only asks: mail scanners open every link. POST unsubscribes."""
    try:
        email = str(signing.loads(token, salt=SALT))
    except signing.BadSignature:
        email = ""
    if email and request.method == "POST":
        EmailOptOut.objects.get_or_create(email=email)
    response = render(
        request,
        "notifications/unsubscribe.html",
        {
            "company": public_company(),
            "shop_url": settings.FRONTEND_URL,
            "email": email,
            "done": bool(email) and request.method == "POST",
        },
        status=200 if email else 400,
    )
    response["Referrer-Policy"] = "no-referrer"
    response["X-Robots-Tag"] = "noindex"
    return response
