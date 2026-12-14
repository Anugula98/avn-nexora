"""Two-step login for every way in, also the Django admin and Wagtail login pages.

Those two pages only ask for a password. A login that still needs a code therefore marks its
session as pending, and until the code is entered that visitor counts as signed out everywhere:
the staff pages lead to the code page, and the API sees an anonymous visitor.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from urllib.parse import urlencode

import pyotp
from django.contrib import admin
from django.contrib.auth import get_user, logout
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth.signals import user_logged_in
from django.core.exceptions import ValidationError
from django.dispatch import receiver
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.utils.functional import SimpleLazyObject
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from accounts import services
from accounts.models import User
from accounts.rbac import user_requires_mfa
from common.ratelimit import get_client_ip, is_rate_limited
from common.services import is_enabled as is_flag_enabled

SESSION_KEY = "two_step"
PENDING = "pending"
DONE = "done"
NEW_SECRET_KEY = "two_step_new_secret"  # noqa: S105
STAFF_PATHS = ("/admin/", "/cms-admin/")


def needs_two_step(user: User) -> bool:
    return (
        user.mfa_enabled
        or user_requires_mfa(user)
        or (bool(user.mfa_secret) and is_flag_enabled("mfa_required"))
    )


def mark_done(request: HttpRequest) -> None:
    request.session[SESSION_KEY] = DONE
    request.session.pop(NEW_SECRET_KEY, None)


@receiver(user_logged_in)
def password_accepted(request: HttpRequest, user: User, **kwargs: Any) -> None:
    """Runs on every login. The shop's login checks the code itself and then calls mark_done."""
    if needs_two_step(user):
        request.session[SESSION_KEY] = PENDING
    else:
        request.session.pop(SESSION_KEY, None)


def _current_user(request: HttpRequest) -> User | AnonymousUser:
    if request.session.get(SESSION_KEY) == PENDING:
        return AnonymousUser()
    return get_user(request)  # type: ignore[return-value]


class TwoStepMiddleware:
    """Must come straight after AuthenticationMiddleware."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.path.startswith(STAFF_PATHS) and self._must_enter_code(request):
            page = reverse("staff-two-step")
            if request.path not in (page, reverse("admin:logout"), reverse("wagtailadmin_logout")):
                target = request.get_full_path() if request.method == "GET" else ""
                return HttpResponseRedirect(f"{page}?{urlencode({'next': target})}")
        # Lazy, so that a public page still does not open the session.
        request.user = SimpleLazyObject(lambda: _current_user(request))  # type: ignore[assignment]
        return self.get_response(request)

    @staticmethod
    def _must_enter_code(request: HttpRequest) -> bool:
        state = request.session.get(SESSION_KEY)
        if state is None:  # signed in before this check existed, or given a staff role since
            user = get_user(request)
            if isinstance(user, User) and needs_two_step(user):
                request.session[SESSION_KEY] = state = PENDING
        return bool(state == PENDING)


def _next_url(request: HttpRequest) -> str:
    target = request.POST.get("next") or request.GET.get("next") or ""
    if url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return reverse("admin:index")


@never_cache
@require_http_methods(["GET", "POST"])
def two_step_view(request: HttpRequest) -> HttpResponse:
    """Enter the code or, on the first login, set up the authenticator app."""
    next_url = _next_url(request)
    user = get_user(request)
    if not isinstance(user, User):
        return HttpResponseRedirect(f"{reverse('admin:login')}?{urlencode({'next': next_url})}")
    if request.session.get(SESSION_KEY) != PENDING:
        return HttpResponseRedirect(next_url)
    if request.method == "POST" and "sign_out" in request.POST:
        logout(request)
        return HttpResponseRedirect(reverse("admin:login"))

    secret = ""
    if not (user.mfa_enabled and user.mfa_secret):
        # Kept in this session until confirmed: nobody else has seen it.
        secret = request.session.get(NEW_SECRET_KEY) or pyotp.random_base32()
        request.session[NEW_SECRET_KEY] = secret

    error = ""
    if request.method == "POST":
        if is_rate_limited("two_step", str(user.pk), limit=5, window_seconds=60):
            error = "Too many attempts. Wait a minute, then try again."
        else:
            try:
                services.finish_two_step_login(
                    user=user,
                    code=request.POST.get("code", "").replace(" ", ""),
                    new_secret=secret,
                    ip_address=get_client_ip(request),  # type: ignore[arg-type]
                    user_agent=request.META.get("HTTP_USER_AGENT", ""),
                )
            except ValidationError as exc:
                error = str(exc.message)
            else:
                request.session.cycle_key()
                mark_done(request)
                return HttpResponseRedirect(next_url)
    context = {
        **admin.site.each_context(request),
        "title": "Set up two-step login" if secret else "Enter your login code",
        "email": user.email,
        "secret": secret,
        "app_link": services.totp_app_link(user, secret) if secret else "",
        "error": error,
        "next": next_url,
    }
    return render(request, "admin/two_step.html", context, status=400 if error else 200)
