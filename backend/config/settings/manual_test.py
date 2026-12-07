"""
Manual local testing settings - uses SQLite for Windows testing
"""
import os

from .base import *  # noqa: F403

DEBUG = True
SECRET_KEY = "manual-test-only-secret-key-not-for-production"  # noqa: S105

# Use SQLite for local testing (no PostgreSQL required)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": "db_manual_test.sqlite3",
    }
}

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

# Razorpay test credentials (can be overridden by env vars)
RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "rzp_test_Tu2CufrCVgqaFt")
RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "V76nAWCJRpwsbfYtCDHdoqaI")
RAZORPAY_WEBHOOK_SECRET = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "V76nAWCJRpwsbfYtCDHdoqaI")
RAZORPAY_MODE = os.environ.get("RAZORPAY_MODE", "test")
