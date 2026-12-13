"""Fast secondary test run on in-memory SQLite (CI job ``backend-sqlite``).

PostgreSQL stays the reference (config.settings.test). SQLite has no row locks or triggers, so
conftest.py skips the transactional and concurrency tests here. Never use it to run the site.
"""

from .test import *  # noqa: F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
        "ATOMIC_REQUESTS": os.environ.get("TEST_ATOMIC_REQUESTS") == "1",  # noqa: F405
    }
}
