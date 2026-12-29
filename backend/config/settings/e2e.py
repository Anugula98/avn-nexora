"""End-to-end test stack (scripts/e2e_stack.py). Never use in production.

Fake payment and shipping providers only: any real provider credential loaded from .env is
removed, so a browser test can never reach Razorpay, Shiprocket or Delhivery. The database is
a dedicated, disposable one (default ``avn_nexora_e2e``).
"""

import os

from .base import *  # noqa: F403

for _env_key in (
    "RAZORPAY_KEY_ID",
    "RAZORPAY_KEY_SECRET",
    "RAZORPAY_WEBHOOK_SECRET",
    "SHIPROCKET_EMAIL",
    "SHIPROCKET_PASSWORD",
    "DELHIVERY_API_KEY",
    "CLOUDINARY_URL",
    "CLOUDINARY_API_KEY",
    "CLOUDINARY_API_SECRET",
):
    os.environ.pop(_env_key, None)
os.environ["DELIVERY_PROVIDER"] = "fake"
# The specs play the courier: webhook calls must carry this token, as in production.
os.environ["SHIPROCKET_WEBHOOK_TOKEN"] = "e2e-courier-token"  # noqa: S105
REQUIRE_SHIPPING_WEBHOOK_TOKEN = True

E2E = True
# The running server is production-like. Seeding sets E2E_SEED=1, because the demo seeders
# refuse to run with DEBUG off.
DEBUG = os.environ.get("E2E_SEED") == "1"
SECRET_KEY = "e2e-only-secret-key-not-for-production"  # noqa: S105
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
REQUIRE_RAZORPAY = False
SHOW_DEMO_PRODUCTS = True  # the e2e catalogue is DEMO data only
DELIVERY_PROVIDER = "fake"
CLOUDINARY_URL = ""
CLOUDINARY_API_KEY = ""
CLOUDINARY_API_SECRET = ""

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("E2E_POSTGRES_DB", "avn_nexora_e2e"),
        "USER": os.environ.get("POSTGRES_USER", "postgres"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "postgres"),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "ATOMIC_REQUESTS": False,  # as in production
        "OPTIONS": {"connect_timeout": int(os.environ.get("DB_CONNECT_TIMEOUT", "5"))},
    }
}

REDIS_URL = os.environ.get("E2E_REDIS_URL", "redis://localhost:6379/5")
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
# Celery reads these variables before Django settings, and .env sets them to the Docker host.
os.environ["CELERY_BROKER_URL"] = REDIS_URL
os.environ["CELERY_RESULT_BACKEND"] = REDIS_URL
# scripts/e2e_stack.py --eager-tasks: run tasks in-process when no Redis 6.2+ is available.
CELERY_TASK_ALWAYS_EAGER = os.environ.get("E2E_CELERY_EAGER") == "1"
CELERY_TASK_EAGER_PROPAGATES = CELERY_TASK_ALWAYS_EAGER
# Redis, as in production: CI serves Django from three processes, and with a cache in each one's
# memory the request limits count separately. scripts/e2e_stack.py empties it at every start.
PRODUCT_LIST_CACHE_SECONDS = 0  # a test must see its own change at once
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": REDIS_URL,
        "KEY_PREFIX": "avn-e2e-cache",
        "OPTIONS": {"CLIENT_CLASS": "django_redis.client.DefaultClient"},
    }
}
DJANGO_REDIS_IGNORE_EXCEPTIONS = False  # a missing Redis must fail the run, not hide the limits

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# One origin: the Next.js server proxies /api/v1 to this backend.
CSRF_TRUSTED_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"]
CORS_ALLOWED_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"]
# The specs play visitors from different addresses with X-Forwarded-For. Never do this on a real
# server: there the visitor writes that header too (launch gate L-61).
CLIENT_IP_HEADER = "X-Forwarded-For"
SHOP_PROXY_SECRET = ""
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

# The personalised journey (e2e/journeys/personalised.spec.ts) uses the page (PROD-099).
PERSONALISED_PRODUCTS_ENABLED = True
