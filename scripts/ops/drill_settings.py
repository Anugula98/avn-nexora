"""Settings for the drills in this folder. Demo data and fake providers only; never deploy them.

Like the e2e settings, with the parts that matter in an outage set as in production: the Redis
cache, PostgreSQL limits and no debug pages.
"""

import os
from pathlib import Path

from config.settings.e2e import *  # noqa: F403

DATABASES["default"]["NAME"] = os.environ.get("POSTGRES_DB", "avn_nexora_e2e")  # noqa: F405
PRIVATE_STORAGE_ROOT = Path(os.environ.get("DRILL_PRIVATE_ROOT", PRIVATE_STORAGE_ROOT))  # noqa: F405
METRICS_TOKEN = os.environ.get("METRICS_TOKEN", "")
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
if os.environ.get("DRILL_REDIS_CACHE") == "1":
    CACHES = {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            "LOCATION": REDIS_URL,  # noqa: F405
            "OPTIONS": {  # as in config/settings/base.py
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
                "IGNORE_EXCEPTIONS": True,
                "SOCKET_CONNECT_TIMEOUT": 2,
                "SOCKET_TIMEOUT": 2,
            },
        }
    }
else:  # the restore drill: no Redis, and no cached rows from another database
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
