import os

from .base import *  # noqa: F403

# Tests must never reach a real payment or courier account, whatever .env holds.
for _env_key in (
    "RAZORPAY_KEY_ID",
    "RAZORPAY_KEY_SECRET",
    "RAZORPAY_WEBHOOK_SECRET",
    "DELIVERY_PROVIDER",
    "DELHIVERY_API_KEY",
    "SHIPROCKET_EMAIL",
    "SHIPROCKET_PASSWORD",
):
    os.environ.pop(_env_key, None)

DEBUG = False
SECRET_KEY = "ci-only-secret-key-not-for-production"  # noqa: S105

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "avn_nexora_test"),
        "USER": os.environ.get("POSTGRES_USER", "postgres"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "postgres"),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        # Off, as in production. TEST_ATOMIC_REQUESTS=1 runs the money tests in the other mode.
        "ATOMIC_REQUESTS": os.environ.get("TEST_ATOMIC_REQUESTS") == "1",
        "OPTIONS": {"connect_timeout": int(os.environ.get("DB_CONNECT_TIMEOUT", "5"))},
    }
}

PRODUCT_LIST_CACHE_SECONDS = 0  # a test must see its own change at once
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "avn-nexora-ci-test",
    }
}

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

CELERY_TASK_ALWAYS_EAGER = True
