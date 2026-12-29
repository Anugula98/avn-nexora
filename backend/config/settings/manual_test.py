"""
Manual local testing settings: PostgreSQL from DATABASE_URL / POSTGRES_* (base settings).

SQLite and the hard-coded Razorpay test credentials were removed in F4; keys come from .env only.
"""
import os

from .base import *  # noqa: F403

DEBUG = True
SECRET_KEY = "manual-test-only-secret-key-not-for-production"  # noqa: S105


PRODUCT_LIST_CACHE_SECONDS = 0  # a test must see its own change at once
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "avn-nexora-manual-test",
    }
}

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

CELERY_TASK_ALWAYS_EAGER = True

# Razorpay test credentials come from the environment (.env), never from this file.
RAZORPAY_MODE = os.environ.get("RAZORPAY_MODE", "test")
