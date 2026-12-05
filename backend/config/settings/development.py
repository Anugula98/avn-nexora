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
