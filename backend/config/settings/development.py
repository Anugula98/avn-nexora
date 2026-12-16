import os

from .base import *  # noqa: F403

DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() in ("true", "1", "yes")
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-only-insecure-key-do-not-use-in-production",
)

EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend",
)
# With the SMTP backend in .env, mails go through a real provider. As in production.py.
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "True").lower() in ("true", "1")
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_TIMEOUT = 10

# ===================================================================
# RAZORPAY SANDBOX CONFIGURATION FOR LOCAL DEVELOPMENT & TESTING
# ===================================================================
# To use Razorpay test mode in development:
# 1. Get test credentials from https://dashboard.razorpay.com/app/settings/api-keys
# 2. Test card: 4111 1111 1111 1111 (any future date, any CVV)
# Default: Uses FakePaymentProvider for instant testing without credentials
# Set env vars to use real Razorpay sandbox:
#   export RAZORPAY_KEY_ID=rzp_test_xxx
#   export RAZORPAY_KEY_SECRET=xxx
#   export RAZORPAY_WEBHOOK_SECRET=xxx
# ===================================================================

RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "").strip()
RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
RAZORPAY_WEBHOOK_SECRET = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip()

# If you want to ENFORCE Razorpay for checkout (no fake provider fallback):
# Set REQUIRE_RAZORPAY=1 in environment
REQUIRE_RAZORPAY = os.environ.get("REQUIRE_RAZORPAY", "").lower() in ("true", "1", "yes")

# ===================================================================
# DELIVERY PROVIDER CONFIGURATION
# ===================================================================
# Options: "fake" (default), "shiprocket", "delhivery"
# For testing without credentials, use "fake" provider
# For Shiprocket: set SHIPROCKET_EMAIL and SHIPROCKET_PASSWORD
# For Delhivery: set DELHIVERY_API_KEY
# ===================================================================

DELIVERY_PROVIDER = os.environ.get("DELIVERY_PROVIDER", "fake").lower().strip()

# Shiprocket credentials (optional - falls back to fake provider)
SHIPROCKET_EMAIL = os.environ.get("SHIPROCKET_EMAIL", "").strip()
SHIPROCKET_PASSWORD = os.environ.get("SHIPROCKET_PASSWORD", "").strip()

# Delhivery API key for testing (optional - falls back to fake provider)
# Get key from https://www.delhivery.com/parcel-panel/
DELHIVERY_API_KEY = os.environ.get("DELHIVERY_API_KEY", "").strip()

# ===================================================================
# LOGGING & DEBUGGING
# ===================================================================
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
        },
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
        "payments": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
        "shipping": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
    },
}

