"""Test settings that take the database from DATABASE_URL instead of the POSTGRES_* variables.

Set DATABASE_URL, then run ``pytest --ds=config.settings.test_postgres``.

pytest creates and drops its own ``test_<name>`` database next to it. Never point this at a hosted
staging or production server.
"""

from .test import *  # noqa: F403

if not os.environ.get("DATABASE_URL"):  # noqa: F405
    raise RuntimeError("Set DATABASE_URL to use config.settings.test_postgres.")

DATABASES = {
    "default": {
        **database_config(os.environ),  # noqa: F405
        "CONN_MAX_AGE": 0,  # concurrency tests open one connection per thread
        "ATOMIC_REQUESTS": os.environ.get("TEST_ATOMIC_REQUESTS") == "1",  # noqa: F405
    }
}
