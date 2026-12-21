import os

from .base import *  # noqa: F403

DEBUG = False

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    raise RuntimeError("DJANGO_SECRET_KEY must be set in production.")

# Production security settings
SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "True").lower() in ("true", "1")
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Container health checks and Prometheus call the API directly over plain http, past any proxy; a
# redirect to https would fail them. No page or secret is served here, and nginx answers 404 to
# /metrics from outside (it also needs METRICS_TOKEN). Django strips the leading "/".
SECURE_REDIRECT_EXEMPT = [r"^healthz$", r"^readyz$", r"^metrics$"]
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# The shop passes /api/v1 through its own address, so the browser only ever talks to the shop:
# cookies need not go to other sites (PROD-102). "None" stays possible through the environment.
SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")
CSRF_COOKIE_SAMESITE = os.environ.get("CSRF_COOKIE_SAMESITE", "Lax")
REQUIRE_RAZORPAY = True
API_DOCS_ENABLED = os.environ.get("API_DOCS_ENABLED", "").lower() in ("true", "1")
REQUIRE_SHIPPING_WEBHOOK_TOKEN = True
REQUIRE_COURIER = True  # see common/checks.py

REQUIRE_MALWARE_SCAN = True  # see common/checks.py
WARN_LOCAL_FILE_STORAGE = os.environ.get("ALLOW_LOCAL_FILE_STORAGE", "").lower() not in (
    "true",
    "1",
)

# Email via SMTP. A stack with no mail provider yet (staging) may set EMAIL_BACKEND to
# django.core.mail.backends.console.EmailBackend, which writes mails to the log instead.
EMAIL_BACKEND = os.environ.get("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "True").lower() in ("true", "1")
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
# Django waits for ever by default; sign-up and password reset send their mail in the request.
EMAIL_TIMEOUT = 10
REQUIRE_EMAIL = True  # see common/checks.py
REQUIRE_CLIENT_IP = True  # see common/checks.py

# Optional Sentry error & performance monitoring
SENTRY_DSN = os.environ.get("SENTRY_DSN", "")
if SENTRY_DSN:
    from config.sentry import init_sentry

    init_sentry(SENTRY_DSN)
