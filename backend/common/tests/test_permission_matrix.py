"""Permission matrix over every API route (F4 security pass).

Routes are read from the URL resolver, so a new route is covered without editing this file.
For every route and HTTP method it serves:

* anonymous callers are refused (401/403, or 404 from a feature flag that is off) unless the
  route is in PUBLIC below, and
* a signed-in customer with no staff role is refused on every RBAC-protected (staff) route,
* and no request answers 500.

PUBLIC is the reviewed list of routes anyone may call. Adding a route to it is a security
decision: say why in the comment beside it. A stale entry (route gone) fails the test too.

Path parameters are filled with values that match nothing (id 999999, slug "no-such-slug"),
and request bodies are empty, so object-level checks are not exercised here; ownership is
tested per feature (for example payments/tests/test_initiate_access.py).
"""

from __future__ import annotations

import re
from collections.abc import Iterator

import pytest
from django.core.cache import cache
from django.urls import URLResolver, get_resolver
from rest_framework.test import APIClient

from accounts.models import User
from accounts.rbac import RBACPermission

PUBLIC: dict[str, set[str]] = {
    # Wagtail read API: published pages, images and documents only.
    "api/v2/cms/pages/": {"get"},
    "api/v2/cms/pages/<int:pk>/": {"get"},
    "api/v2/cms/pages/find/": {"get"},
    "api/v2/cms/images/": {"get"},
    "api/v2/cms/images/<int:pk>/": {"get"},
    "api/v2/cms/images/find/": {"get"},
    "api/v2/cms/documents/": {"get"},
    "api/v2/cms/documents/<int:pk>/": {"get"},
    "api/v2/cms/documents/find/": {"get"},
    # Published editorial content (filtered to .live().public() pages in editorial.storefront).
    "api/v2/cms/storefront/": {"get"},
    "api/v2/cms/services/": {"get"},
    "api/v2/cms/landing/<slug:slug>/": {"get"},
    "api/v2/cms/blog/": {"get"},
    "api/v2/cms/blog/<slug:slug>/": {"get"},
    # Unsubscribe link in an email: the signed address in it is the permission. It shows only that
    # address, which the reader of the email has, and can only stop optional emails.
    "api/email/unsubscribe/<str:token>/": {"get"},
    # Live homepage banners: text, links and public Cloudinary addresses.
    "api/banners/": {"get"},
    # OpenAPI schema and Swagger UI (decision recorded in docs/SECURITY.md).
    "api/schema/": {"get"},
    "api/docs/": {"get"},
    # Sign-up, sign-in and recovery.
    "api/v1/auth/csrf/": {"get"},
    "api/v1/auth/register/": {"post"},
    "api/v1/auth/verify-email/": {"post"},
    "api/v1/auth/verify-email/resend/": {"post"},  # cannot sign in yet; same answer for all
    "api/v1/auth/login/": {"post"},
    # Print agent enrolment: a one-time code (15 min, single use, hashed) is the credential;
    # limited to 10 tries an hour per address. Hidden while label_management is off.
    "api/v1/labelprint/agent/enrol/": {"post"},
    "api/v1/auth/password-reset/": {"post"},
    "api/v1/auth/password-reset/confirm/": {"post"},
    # Public catalogue, tax and price information.
    "api/v1/catalog/brands/": {"get"},
    "api/v1/catalog/categories/": {"get"},
    "api/v1/catalog/products/": {"get"},
    "api/v1/catalog/facets/": {"get"},
    "api/v1/catalog/spool-prices/": {"get"},
    "api/v1/catalog/products/<slug:slug>/": {"get"},
    "api/v1/catalog/search/suggestions/": {"get"},
    "api/v1/catalog/compare/": {"get"},
    # "Notify me" needs no account. Rate-limited, and the answer does not tell who asked before.
    "api/v1/catalog/stock-alerts/": {"post"},
    "api/v1/catalog/attributes/schema/": {"get"},
    "api/v1/catalog/compatibility/types/": {"get"},
    "api/v1/catalog/compatibility/check/": {"get"},
    "api/v1/catalog/products/<slug:slug>/compatible/": {"get"},
    # Only what staff published, with the first name of the writer.
    "api/v1/catalog/products/<slug:slug>/reviews/": {"get"},
    "api/v1/catalog/products/<slug:slug>/questions/": {"get"},
    "api/v1/tax/jurisdictions/": {"get"},
    "api/v1/tax/validate-gstin/": {"post"},
    "api/v1/tax/estimate/": {"post"},
    "api/v1/tax/products/<slug:slug>/": {"get"},
    "api/v1/inventory/availability/<int:variant_id>/": {"get"},
    "api/v1/pricing/estimate/": {"post"},
    "api/v1/pricing/currencies/": {"get"},
    "api/v1/pricing/customer-groups/": {"get"},
    "api/v1/pricing/resolve/": {"get"},
    "api/v1/media/resolve/variant/<int:variant_id>/": {"get"},
    # Guest cart and checkout (scoped to the visitor's session).
    "api/v1/cart/": {"get"},
    "api/v1/cart/badges/": {"get"},
    "api/v1/cart/items/": {"post"},
    "api/v1/cart/items/<int:variant_id>/": {"delete"},
    "api/v1/promotions/validate/": {"post"},
    "api/v1/checkout/sessions/": {"post"},
    "api/v1/checkout/sessions/<str:session_token>/confirm/": {"post"},
    # Public PIN-code delivery estimate on product and checkout pages.
    "api/v1/shipping/estimate/": {"get"},
    # Guest order access: needs the order's email or lookup token (orders.services).
    "api/v1/orders/<str:order_number>/": {"get"},
    # Only the order in the visitor's own session or account (orders/tests/test_unpaid_order.py).
    "api/v1/orders/unpaid/": {"get"},
    "api/v1/orders/unpaid/back-to-cart/": {"post"},
    "api/v1/orders/<str:order_number>/tracking/": {"get", "post"},
    "api/v1/payments/orders/<str:order_number>/initiate/": {"post"},
    "api/v1/payments/verify/": {"post"},  # Razorpay signature check
    # Provider webhooks: authenticated by signature or shared token, not by session.
    "api/v1/payments/webhook/": {"post"},
    "api/v1/shipping/webhook/": {"post"},
    "api/v1/support/inbound-email/": {"post"},
    # Guest 3D-print uploads, scoped to the visitor's session (printing.services).
    "api/v1/printing/options/": {"get"},
    "api/v1/printing/uploads/init/": {"post"},
    "api/v1/printing/files/": {"get"},
    "api/v1/printing/files/<uuid:file_id>/": {"get"},
    "api/v1/printing/files/<uuid:file_id>/direct-upload/": {"put"},
    "api/v1/printing/files/<uuid:file_id>/complete/": {"post"},
    "api/v1/printing/files/<uuid:file_id>/download-url/": {"get"},
    "api/v1/printing/files/<uuid:file_id>/signed-download/": {"get"},
    "api/v1/printing/files/<uuid:file_id>/configure/": {"post"},
    "api/v1/printing/personalised/types/": {"get"},
    # Enquiries and help centre.
    "api/v1/b2b/enquiries/": {"post"},
    "api/v1/support/kb/": {"get"},
    "api/v1/support/kb/suggest/": {"get"},
    # Published CMS content.
    "api/v1/cms/about/": {"get"},
    "api/v1/cms/seller/": {"get"},
    "api/v1/cms/contact/": {"post"},
    "api/v1/cms/banners/": {"get"},
    "api/v1/cms/navigation/": {"get"},
    "api/v1/cms/pages/<slug:slug>/": {"get"},
    "api/v1/cms/legal/": {"get"},
    "api/v1/cms/blog/": {"get"},
    "api/v1/cms/blog/<slug:slug>/": {"get"},
    "api/v1/cms/sitemap/": {"get"},
    "api/v1/cms/redirects/resolve/": {"get"},
}

REFUSED = {401, 403}
FILL = {
    "int": "999999",
    "slug": "no-such-slug",
    "str": "AVN-20260101-00000000",
    "uuid": "00000000-0000-0000-0000-000000000000",
    "path": "no/such/path",
}


def _walk(patterns, prefix: str = "") -> Iterator[tuple[str, object]]:
    for pattern in patterns:
        if isinstance(pattern, URLResolver):
            yield from _walk(pattern.url_patterns, prefix + str(pattern.pattern))
        else:
            yield prefix + str(pattern.pattern), pattern.callback


def _route_name(raw: str) -> str:
    return raw.replace("^", "").replace("$", "")


def _concrete(route: str) -> str:
    path = re.sub(r"<(?:(\w+):)?\w+>", lambda m: FILL.get(m.group(1) or "str", "x"), route)
    path = re.sub(r"\(\?P<\w+>[^)]*\)", "1", path)
    return "/" + path


def _methods(callback) -> list[str]:
    actions = getattr(callback, "actions", None)
    if actions:
        return sorted(actions)
    cls = getattr(callback, "cls", None) or getattr(callback, "view_class", None)
    if cls is None:
        return ["get"]
    return sorted(
        m for m in cls.http_method_names if m not in ("options", "head") and hasattr(cls, m)
    )


def _is_rbac(callback) -> bool:
    cls = getattr(callback, "cls", None)
    if cls is None:
        return False
    return any(
        isinstance(p, type) and issubclass(p, RBACPermission) for p in cls.permission_classes
    )


def _uses_feature_flag(callback) -> bool:
    cls = getattr(callback, "cls", None)
    if cls is None:
        return False
    return any(p.__name__.startswith("FlagRequired") for p in cls.permission_classes)


ROUTES = sorted(
    (_route_name(raw), callback)
    for raw, callback in _walk(get_resolver().url_patterns)
    if _route_name(raw).startswith("api/")
)
CASES = [(route, method, cb) for route, cb in ROUTES for method in _methods(cb)]


def _call(client: APIClient, method: str, route: str):
    cache.clear()  # no throttling carry-over between cases
    return getattr(client, method)(_concrete(route), {}, format="json")


def test_the_matrix_covers_the_whole_api():
    assert len(ROUTES) > 250, "URL enumeration found too few API routes"


def test_public_list_has_no_stale_entries():
    served = {route: set(_methods(cb)) for route, cb in ROUTES}
    stale = {r: m - served.get(r, set()) for r, m in PUBLIC.items() if m - served.get(r, set())}
    assert not stale, f"PUBLIC lists routes/methods that no longer exist: {stale}"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("route", "method", "callback"), CASES, ids=[f"{m} {r}" for r, m, _ in CASES]
)
def test_anonymous_access(route, method, callback):
    res = _call(APIClient(raise_request_exception=False), method, route)
    assert res.status_code != 500, f"{method.upper()} /{route} crashed for an anonymous caller"
    if method in PUBLIC.get(route, set()):
        return
    allowed = REFUSED | ({404} if _uses_feature_flag(callback) else set())
    assert res.status_code in allowed, (
        f"{method.upper()} /{route} answered {res.status_code} to an anonymous caller; "
        "refuse it, or add it to PUBLIC with a reason"
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("route", "method", "callback"),
    [c for c in CASES if _is_rbac(c[2])],
    ids=[f"{m} {r}" for r, m, cb in CASES if _is_rbac(cb)],
)
def test_customers_are_refused_on_staff_routes(route, method, callback):
    customer = User.objects.create_user(
        email="matrix-customer@example.com", password="x-Long-pass-1"
    )
    client = APIClient(raise_request_exception=False)
    client.force_authenticate(customer)
    res = _call(client, method, route)
    allowed = {403} | ({404} if _uses_feature_flag(callback) else set())
    assert res.status_code in allowed, (
        f"{method.upper()} /{route} answered {res.status_code} to a customer with no staff role"
    )
